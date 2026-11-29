"""Open a baked Fishfold terrain in QGIS and check its shoreline and contours.

Run with the QGIS Python environment: python bellcliff_qgis.py <surface.ffh> <output directory>.
The exported GeoTIFF and GeoPackage use a local grid in game metres, not real-world coordinates.
"""

from pathlib import Path
import struct
import sys

import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import (
    QgsApplication, QgsColorRampShader, QgsMapRendererParallelJob, QgsMapSettings,
    QgsProject, QgsRasterLayer, QgsRasterShader, QgsReferencedRectangle, QgsSingleBandPseudoColorRenderer, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor


def export(source, directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    header_size = struct.calcsize("<4siiiii")
    with source.open("rb") as stream:
        magic, x_min, z_min, step, width, height = struct.unpack("<4siiiii", stream.read(header_size))
        if magic not in (b"FFH1", b"FFH2"):
            raise ValueError("Not a Fishfold terrain raster")
        elevation = np.fromfile(stream, dtype="<f4", count=width * height).reshape(height, width)
        shore = np.fromfile(stream, dtype="<f4", count=width * height).reshape(height, width)
        habitat = np.fromfile(stream, dtype="u1").reshape(height, width, 3) if magic == b"FFH2" else None

    start_x, start_z = -x_min // step, -z_min // step
    if (not np.isfinite(elevation).all() or not np.isfinite(shore).all()
            or np.any((elevation < 0) != (shore > 0))
            or not elevation[start_z + 5, start_x] > 0
            or not elevation[start_z - 4, start_x + 3] < -.55):
        raise ValueError(f"{name}: inconsistent shore, terrain or start")

    srs = osr.SpatialReference()
    srs.SetLocalCS("Fishfold game metres")
    srs.SetLinearUnits("metre", 1.0)
    dem_path = directory / (name + "_terrain.tif")
    contour_path = directory / (name + "_contours.gpkg")

    def raster(path, bands, pixel_type):
        ds = gdal.GetDriverByName("GTiff").Create(str(path), width, height, bands, pixel_type, ["COMPRESS=DEFLATE"])
        ds.SetGeoTransform((x_min - step * .5, step, 0, z_min + step * (height - .5), 0, -step))
        ds.SetProjection(srs.ExportToWkt())
        return ds

    dem = raster(dem_path, 1, gdal.GDT_Float32)
    band = dem.GetRasterBand(1)
    band.WriteArray(elevation[::-1])
    band.FlushCache()
    masks = []
    if habitat is not None:
        for index, key, label in ((0, "woods", "Zadrzewienie"), (1, "gravel", "Brzeg mineralny"), (2, "wet", "Strefy wilgotne")):
            path = directory / f"{name}_{key}.tif"
            mask = raster(path, 1, gdal.GDT_Byte)
            mask.GetRasterBand(1).WriteArray(habitat[::-1, :, index])
            mask = None
            masks.append((path, label))
    contour_driver = ogr.GetDriverByName("GPKG")
    if contour_path.exists():
        contour_driver.DeleteDataSource(str(contour_path))
    contours = contour_driver.CreateDataSource(str(contour_path))
    lines = contours.CreateLayer("contours", srs, ogr.wkbLineString)
    lines.CreateField(ogr.FieldDefn("elevation", ogr.OFTReal))
    status = gdal.ContourGenerateEx(band, lines, [
        "FIXED_LEVELS=-30,-25,-20,-15,-10,-5,-2,-1,0,1,5,10,15,20,25,35,45", "ELEV_FIELD=0",
    ])
    if status != 0:
        raise RuntimeError(f"Contour generation failed: GDAL error {status}")
    contours = lines = band = dem = None
    print(f"{name}: {np.count_nonzero(elevation < 0) * step**2} m² of water, deepest {-elevation.min():.1f} m")
    return dem_path, contour_path, masks


def render(dem_path, contour_path, masks, directory, name):
    project = QgsProject.instance()
    elevation = QgsRasterLayer(str(dem_path), "Teren i dno — metry")
    lines = QgsVectorLayer(str(contour_path) + "|layername=contours", "Linia brzegu izobaty i poziomice", "ogr")
    if not elevation.isValid() or not lines.isValid() or lines.featureCount() == 0:
        raise RuntimeError("The terrain and contours must open in QGIS")
    project.setCrs(elevation.crs())
    colour = QgsColorRampShader(-28, 45)
    colour.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(height, QColor(hex_colour), label)
        for height, hex_colour, label in (
            (-28, "#14283e", "28 m"), (-12, "#1e415a", "12 m"), (-5, "#2b7282", "5 m"), (-2, "#529c9b", "2 m"),
            (0, "#d4c69c", "brzeg"), (2, "#7e986b", "2 m n.p.w."),
            (12, "#4b6547", "12 m n.p.w."), (28, "#918e7b", "28 m n.p.w."), (45, "#b9b09f", "45 m n.p.w."),
        )
    ])
    shader = QgsRasterShader(-28, 45)
    shader.setRasterShaderFunction(colour)
    elevation.setRenderer(QgsSingleBandPseudoColorRenderer(elevation.dataProvider(), 1, shader))
    lines.renderer().symbol().setColor(QColor(40, 54, 49, 135))
    lines.renderer().symbol().setWidth(.18)
    project.addMapLayer(elevation)
    for path, label in masks:
        layer = QgsRasterLayer(str(path), label)
        if not layer.isValid():
            raise RuntimeError(f"Could not open {path}")
        project.addMapLayer(layer)
        project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
    project.addMapLayer(lines)
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(elevation.extent(), elevation.crs()))
    if not project.write(str(directory / (("Bellcliff_Lake" if name == "bellcliff" else name) + ".qgz"))):
        raise RuntimeError("QGIS project could not be saved")
    settings = QgsMapSettings()
    settings.setDestinationCrs(elevation.crs())
    settings.setLayers([lines, elevation])
    settings.setExtent(elevation.extent())
    settings.setOutputSize(QSize(1180, 1024))
    job = QgsMapRendererParallelJob(settings)
    job.start()
    job.waitForFinished()
    if not job.renderedImage().save(str(directory / (name + "_qgis.png"))):
        raise RuntimeError("QGIS preview could not be saved")
    print(f"QGIS verified the raster and {lines.featureCount()} contours")
    project.clear()


if __name__ == "__main__":
    gdal.UseExceptions()
    osr.UseExceptions()
    destination = Path(sys.argv[2]).resolve()
    QgsApplication.setPrefixPath(str(Path(sys.executable).parent.parent / "apps/qgis"), True)
    app = QgsApplication([], False)
    app.initQgis()
    try:
        source = Path(sys.argv[1]).resolve()
        if source.is_dir():
            for path in sorted(source.glob("*/surface.ffh")):
                name = path.parent.name
                directory = destination / name
                render(*export(path, directory, name), directory, name)
        else:
            render(*export(source, destination, "bellcliff"), destination, "bellcliff")
    finally:
        app.exitQgis()

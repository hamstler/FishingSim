"""Open the baked Bellcliff terrain in QGIS and check its shoreline and contours.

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


def export(source, directory):
    directory.mkdir(parents=True, exist_ok=True)
    header_size = struct.calcsize("<4siiiii")
    with source.open("rb") as stream:
        magic, x_min, z_min, step, width, height = struct.unpack("<4siiiii", stream.read(header_size))
        if magic != b"FFH1":
            raise ValueError("Not a Fishfold terrain raster")
        elevation = np.fromfile(stream, dtype="<f4", count=width * height).reshape(height, width)

    srs = osr.SpatialReference()
    srs.SetLocalCS("Fishfold Bellcliff game metres")
    srs.SetLinearUnits("metre", 1.0)
    dem_path = directory / "bellcliff_terrain.tif"
    contour_path = directory / "bellcliff_contours.gpkg"
    dem = gdal.GetDriverByName("GTiff").Create(str(dem_path), width, height, 1, gdal.GDT_Float32)
    dem.SetGeoTransform((x_min - step * .5, step, 0, z_min + step * (height - .5), 0, -step))
    dem.SetProjection(srs.ExportToWkt())
    band = dem.GetRasterBand(1)
    band.WriteArray(elevation[::-1])
    band.FlushCache()
    contour_driver = ogr.GetDriverByName("GPKG")
    if contour_path.exists():
        contour_driver.DeleteDataSource(str(contour_path))
    contours = contour_driver.CreateDataSource(str(contour_path))
    lines = contours.CreateLayer("contours", srs, ogr.wkbLineString)
    lines.CreateField(ogr.FieldDefn("elevation", ogr.OFTReal))
    status = gdal.ContourGenerateEx(band, lines, [
        "FIXED_LEVELS=-10,-5,-2,0,5,10,15,20,25", "ELEV_FIELD=0",
    ])
    if status != 0:
        raise RuntimeError(f"Contour generation failed: GDAL error {status}")
    contours = lines = band = dem = None
    return dem_path, contour_path


def render(dem_path, contour_path, directory):
    project = QgsProject.instance()
    elevation = QgsRasterLayer(str(dem_path), "Teren i dno — metry")
    lines = QgsVectorLayer(str(contour_path) + "|layername=contours", "Linia brzegu izobaty i poziomice", "ogr")
    if not elevation.isValid() or not lines.isValid() or lines.featureCount() == 0:
        raise RuntimeError("The terrain and contours must open in QGIS")
    project.setCrs(elevation.crs())
    colour = QgsColorRampShader(-12, 28)
    colour.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(height, QColor(hex_colour), label)
        for height, hex_colour, label in (
            (-12, "#1e415a", "12 m"), (-5, "#2b7282", "5 m"), (-2, "#529c9b", "2 m"),
            (0, "#d4c69c", "brzeg"), (2, "#7e986b", "2 m n.p.w."),
            (12, "#4b6547", "12 m n.p.w."), (28, "#b9b09f", "28 m n.p.w."),
        )
    ])
    shader = QgsRasterShader(-12, 28)
    shader.setRasterShaderFunction(colour)
    elevation.setRenderer(QgsSingleBandPseudoColorRenderer(elevation.dataProvider(), 1, shader))
    lines.renderer().symbol().setColor(QColor(40, 54, 49, 135))
    lines.renderer().symbol().setWidth(.18)
    project.addMapLayer(elevation)
    project.addMapLayer(lines)
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(elevation.extent(), elevation.crs()))
    if not project.write(str(directory / "Bellcliff_Lake.qgz")):
        raise RuntimeError("QGIS project could not be saved")
    settings = QgsMapSettings()
    settings.setDestinationCrs(elevation.crs())
    settings.setLayers([lines, elevation])
    settings.setExtent(elevation.extent())
    settings.setOutputSize(QSize(1180, 1024))
    job = QgsMapRendererParallelJob(settings)
    job.start()
    job.waitForFinished()
    if not job.renderedImage().save(str(directory / "bellcliff_qgis.png")):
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
        grids = export(Path(sys.argv[1]).resolve(), destination)
        render(*grids, destination)
    finally:
        app.exitQgis()

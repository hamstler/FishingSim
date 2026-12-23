"""Shared metre UVs and static ambient occlusion for the Blender building exporters."""
from math import cos, sin, sqrt
from mathutils.bvhtree import BVHTree

TIMBER={'Cedar','Oak','Honey','Red','Green','Blue','Lime'}

def surface(mat,axis,quad,local,dim,center,off,stripe,grain):
    u,v=[i for i in range(3) if i!=axis]
    if mat=='Lime':
        # The white painted set has vertical grain.
        if dim[u]>dim[v]:u,v=v,u
        return [(local[j][u]+off,local[j][v]+stripe) for j in quad],False
    if mat in TIMBER:
        # The 1.8 m scan has thirteen horizontal planks with a seam half a
        # plank in from either edge. A beam must not inherit a seam down its centre.
        length=max(range(3),key=lambda j:dim[j]) if grain is None else grain
        if axis==length and min(dim[u],dim[v])<.4:
            return [(local[j][u]+.07+off*.087,local[j][v]-.16) for j in quad],True
        if dim[u]<dim[v]:u,v=v,u
        span=min(dim[v],.118) if dim[v]<.38 else dim[v]
        return [(off+local[j][u],stripe+local[j][v]*span/dim[v]) for j in quad],False
    if mat=='Slate' and axis==2 and dim[1]>2:
        # Across the eaves first, then up the pitch. One UV origin per slope.
        return [(local[j].y, -abs(center.x)-local[j].x*(1 if center.x>0 else -1)) for j in quad],False
    return [(local[j][u]+off,local[j][v]+center[v]) for j in quad],False

def bake(mesh,faces,verts,ends,materials):
    # A small deterministic cosine-weighted hemisphere, baked once per face corner.
    # Tangential offsets avoid the false dark seams of rays fired exactly on a joint.
    tree=BVHTree.FromPolygons(verts,faces)
    col=mesh.color_attributes.new(name='Surface',type='FLOAT_COLOR',domain='CORNER')
    for f in mesh.polygons:
        material=materials[f.material_index].name
        normal=f.normal
        tangent=normal.orthogonal().normalized()
        bitangent=normal.cross(tangent)
        rays=[]
        for i in range(12):
            r=sqrt((i+.5)/12)
            a=i*2.39996323
            rays.append(normal*sqrt(1-r*r)+r*(tangent*cos(a)+bitangent*sin(a)))
        part=f.index//6
        tint=.81+.18*((part*127+13)%109)/109 if material in TIMBER else .98
        for loop in f.loop_indices:
            pos=mesh.vertices[mesh.loops[loop].vertex_index].co
            p=pos.lerp(f.center,.057)+normal*.004
            shade=0.
            for ray in rays:
                hit=tree.ray_cast(p,ray,.34)[3]
                if hit is not None:shade+=1-hit/.34
            factor=tint*(1-.48*shade/12)
            col.data[loop].color=(factor,factor,factor,.22 if ends[f.index] else 1.)

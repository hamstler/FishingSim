import numpy as np, pygltflib
CT={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}
NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
class Glb:
    def __init__(s,path):
        s.g=pygltflib.GLTF2().load(path); s.blob=bytearray(s.g.binary_blob())
    def view(s,ai):
        a=s.g.accessors[ai]; bv=s.g.bufferViews[a.bufferView]; n=NC[a.type]; dt=np.dtype(CT[a.componentType])
        off=(bv.byteOffset or 0)+(a.byteOffset or 0); stride=bv.byteStride or dt.itemsize*n
        assert stride==dt.itemsize*n, 'strided'
        return np.frombuffer(s.blob,dtype=dt,count=a.count*n,offset=off).reshape(a.count,n) if n>1 else np.frombuffer(s.blob,dtype=dt,count=a.count,offset=off)
    def save(s,path):
        s.g.set_binary_blob(bytes(s.blob)); s.g.save_binary(path)

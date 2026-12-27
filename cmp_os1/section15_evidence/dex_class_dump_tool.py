import sys, zipfile, struct

def load_dex(apk_path):
    z = zipfile.ZipFile(apk_path)
    return z.read('classes.dex')

def uleb128(data, off):
    result = 0
    shift = 0
    while True:
        b = data[off]
        off += 1
        result |= (b & 0x7f) << shift
        if (b & 0x80) == 0:
            break
        shift += 7
    return result, off

def sleb128(data, off):
    result = 0
    shift = 0
    b = 0
    while True:
        b = data[off]
        off += 1
        result |= (b & 0x7f) << shift
        shift += 7
        if (b & 0x80) == 0:
            break
    if (b & 0x40) and shift < 32:
        result -= (1 << shift)
    return result, off

class Dex:
    def __init__(self, data):
        self.d = data
        self.string_ids_size, self.string_ids_off = struct.unpack_from('<II', data, 0x38)
        self.type_ids_size, self.type_ids_off = struct.unpack_from('<II', data, 0x40)
        self.proto_ids_size, self.proto_ids_off = struct.unpack_from('<II', data, 0x48)
        self.field_ids_size, self.field_ids_off = struct.unpack_from('<II', data, 0x50)
        self.method_ids_size, self.method_ids_off = struct.unpack_from('<II', data, 0x58)
        self.class_defs_size, self.class_defs_off = struct.unpack_from('<II', data, 0x60)

    def string(self, idx):
        off = struct.unpack_from('<I', self.d, self.string_ids_off + idx*4)[0]
        _, off = uleb128(self.d, off)
        end = self.d.index(b'\x00', off)
        return self.d[off:end].decode('utf-8', errors='replace')

    def type_desc(self, idx):
        sidx = struct.unpack_from('<I', self.d, self.type_ids_off + idx*4)[0]
        return self.string(sidx)

    def method_name_and_class(self, idx):
        class_idx, proto_idx, name_idx = struct.unpack_from('<HHI', self.d, self.method_ids_off + idx*8)
        return self.type_desc(class_idx), self.string(name_idx)

    def find_class_def(self, type_descriptor):
        for i in range(self.class_defs_size):
            off = self.class_defs_off + i*32
            class_idx = struct.unpack_from('<I', self.d, off)[0]
            if self.type_desc(class_idx) == type_descriptor:
                return off
        return None

    def dump_class(self, type_descriptor):
        off = self.find_class_def(type_descriptor)
        if off is None:
            print("NOT FOUND:", type_descriptor)
            return
        class_idx, access_flags, superclass_idx, interfaces_off, source_file_idx, annotations_off, class_data_off, static_values_off = struct.unpack_from('<8I', self.d, off)
        print("class:", type_descriptor)
        print(" access_flags:", hex(access_flags))
        print(" superclass:", self.type_desc(superclass_idx) if superclass_idx != 0xffffffff else None)
        if source_file_idx != 0xffffffff:
            print(" source_file:", self.string(source_file_idx))
        else:
            print(" source_file: <none>")
        if interfaces_off:
            size = struct.unpack_from('<I', self.d, interfaces_off)[0]
            ifaces = []
            for i in range(size):
                tidx = struct.unpack_from('<H', self.d, interfaces_off+4+i*2)[0]
                ifaces.append(self.type_desc(tidx))
            print(" interfaces:", ifaces)
        if class_data_off:
            off2 = class_data_off
            static_fields_size, off2 = uleb128(self.d, off2)
            instance_fields_size, off2 = uleb128(self.d, off2)
            direct_methods_size, off2 = uleb128(self.d, off2)
            virtual_methods_size, off2 = uleb128(self.d, off2)
            print(" static_fields:", static_fields_size, "instance_fields:", instance_fields_size,
                  "direct_methods:", direct_methods_size, "virtual_methods:", virtual_methods_size)
            # parse direct methods
            method_idx = 0
            print(" direct methods:")
            for i in range(direct_methods_size):
                diff, off2 = uleb128(self.d, off2)
                method_idx += diff
                access, off2 = uleb128(self.d, off2)
                code_off, off2 = uleb128(self.d, off2)
                cls, name = self.method_name_and_class(method_idx)
                print("   ", name, "access", hex(access), "code_off", code_off)
            method_idx = 0
            print(" virtual methods:")
            for i in range(virtual_methods_size):
                diff, off2 = uleb128(self.d, off2)
                method_idx += diff
                access, off2 = uleb128(self.d, off2)
                code_off, off2 = uleb128(self.d, off2)
                cls, name = self.method_name_and_class(method_idx)
                print("   ", name, "access", hex(access), "code_off", code_off)
        else:
            print(" class_data: <none> (no fields/methods - marker/empty class)")

if __name__ == '__main__':
    apk = sys.argv[1]
    cls = sys.argv[2]
    dex = Dex(load_dex(apk))
    dex.dump_class(cls)

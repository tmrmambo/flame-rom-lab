import importlib.util
spec = importlib.util.spec_from_file_location("pa", r"C:\Users\mujica\flame-lab\ci\patch_apk.py"); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
blk = """
    .locals 1
    .param p1, "o"    # Ljava/io/OutputStream;
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation
    sget-object v0, Lx/Conn$NetworkError;->NETWORK_ERROR:Lx/Conn$NetworkError;
    return-object v0
"""
print(pa.instruction_lines(blk))
print(pa.__file__ if hasattr(pa, "__file__") else "no file")

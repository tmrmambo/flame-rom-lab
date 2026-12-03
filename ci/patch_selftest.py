import importlib.util
spec = importlib.util.spec_from_file_location("pa", r"C:\Users\mujica\flame-lab\ci\patch_apk.py"); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
S = """.class public Lx/Utils;
.super Ljava/lang/Object;

.method public static f(Landroid/content/Context;)V
    .locals 3
    .param p0, "context"    # Landroid/content/Context;

    .line 10
    new-instance v0, Lx/Worker;
    invoke-direct {v0, p0}, Lx/Worker;-><init>(Landroid/content/Context;)V
    invoke-virtual {v0}, Lx/Worker;->execute()V
    const-string v1, "keep me"
    invoke-static {v1}, Landroid/util/Log;->i(Ljava/lang/String;)I
    return-void
.end method

.method public static g()J
    .locals 4
    const-wide/16 v0, 0x5
    return-wide v0
.end method

.method protected request(Ljava/io/OutputStream;)Lx/Conn$NetworkError;
    .locals 5
    .param p1, "o"    # Ljava/io/OutputStream;
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation

    const/4 v0, 0x0
    return-object v0
.end method
"""
# 1 line edit: delete the execute call, keep the rest
t, n, cnt = pa.edit_method(S, "f", "(Landroid/content/Context;)V", [{"find": r"^invoke-virtual \{v0\}, Lx/Worker;->execute\(\)V$", "replace": "", "expect": 1}])
print("edit:", n, cnt); print(t.split(".method public static g")[0])
# 2 wide zero
t2, n = pa.replace_method(S, "g", "()J", "return-zero-wide"); print("wide:", n, pa.check_method(t2, "g", "()J", pa.body_for({"body": "return-zero-wide"})[1]))
# 3 raw body with a label
sp = {"body": "raw", "locals": 2, "lines": ["const/4 v0, 0x0", ":done", "return-object v0"]}
t3, n = pa.replace_method(S, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", "raw", sp); print("raw:", n, pa.check_method(t3, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", pa.body_for(sp)[1]))
print(t3.split(".method protected")[1])
# 4 regression of the old cases
t4, n = pa.replace_method(S, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", "enum:Lx/Conn$NetworkError;->NETWORK_ERROR"); print("enum:", n, pa.check_method(t4, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", pa.body_for({"body": "enum:Lx/Conn$NetworkError;->NETWORK_ERROR"})[1])[0])

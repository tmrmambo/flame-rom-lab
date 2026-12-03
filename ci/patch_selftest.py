import sys, importlib.util
spec = importlib.util.spec_from_file_location("pa", r"C:\Users\mujica\flame-lab\ci\patch_apk.py"); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
S = """.class public Lx/Utils;
.super Ljava/lang/Object;

.method public static scheduleCloudControlJobs(Landroid/content/Context;)V
    .locals 3
    const-string v0, "a"
    invoke-static {v0}, Landroid/util/Log;->i(Ljava/lang/String;)I
    return-void
.end method

.method protected request(Ljava/io/OutputStream;)Lx/Conn$NetworkError;
    .locals 5
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation
    .param p1, "o"    # Ljava/io/OutputStream;
        .annotation runtime Lfoo/Bar;
        .end annotation
    .end param

    const/4 v0, 0x0
    return-object v0
.end method

.method public static other()V
    .locals 0
    return-void
.end method
"""
t, n = pa.replace_method(S, "scheduleCloudControlJobs", "(Landroid/content/Context;)V", "return-void"); print("n", n)
t, n = pa.replace_method(t, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", "enum:Lx/Conn$NetworkError;->NETWORK_ERROR"); print("n", n)
print(t)
t2, n = pa.replace_method(S, "nothere", "()V", "return-void"); print("missing ->", n)

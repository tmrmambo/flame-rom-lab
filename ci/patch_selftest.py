import importlib.util
spec = importlib.util.spec_from_file_location("pa", r"C:\Users\mujica\flame-lab\ci\patch_apk.py"); pa = importlib.util.module_from_spec(spec); spec.loader.exec_module(pa)
REAL = """.class public Lx/Utils;
.super Ljava/lang/Object;

.method public static scheduleCloudControlJobs(Landroid/content/Context;)V
    .locals 0
    .param p0, "context"    # Landroid/content/Context;

    .line 196
    const-string v0, "scheduleCloudControlJobs"

    invoke-static {v0}, Lx/Utils;->log(Ljava/lang/String;)V

    .line 197
    new-instance v0, Lx/Utils$1;

    invoke-direct {v0, p0}, Lx/Utils$1;-><init>(Landroid/content/Context;)V

    invoke-virtual {v0}, Ljava/lang/Thread;->start()V

    .line 250
    return-void
.end method

.method protected request(Ljava/io/OutputStream;)Lx/Conn$NetworkError;
    .locals 5
    .param p1, "outputStream"    # Ljava/io/OutputStream;
    .annotation system Ldalvik/annotation/Throws;
        value = {
            Ljava/io/IOException;
        }
    .end annotation

    .line 151
    iget-object v0, p0, Lx/Conn;->mUrl:Ljava/net/URL;

    if-nez v0, :cond_0

    :try_start_0
    nop
    :try_end_0
    .catch Ljava/lang/Exception; {:try_start_0 .. :try_end_0} :catch_0

    :catch_0
    :cond_0
    const/4 v0, 0x0
    return-object v0
.end method
"""
t, n = pa.replace_method(REAL, "scheduleCloudControlJobs", "(Landroid/content/Context;)V", "return-void")
ok, got = pa.check_method(t, "scheduleCloudControlJobs", "(Landroid/content/Context;)V", ["return-void"]); print("single-line .param case:", n, ok, got)
t, n = pa.replace_method(t, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", "enum:Lx/Conn$NetworkError;->NETWORK_ERROR")
ok, got = pa.check_method(t, "request", "(Ljava/io/OutputStream;)Lx/Conn$NetworkError;", pa.body_for({"body": "enum:Lx/Conn$NetworkError;->NETWORK_ERROR"})[1]); print("annotation + param + try/catch case:", n, ok, got)
print(t)
# the buggy original behaviour would have left instructions: confirm the check would catch it
bad = REAL
ok, got = pa.check_method(bad, "scheduleCloudControlJobs", "(Landroid/content/Context;)V", ["return-void"]); print("unpatched text detected as not patched:", (not ok), len(got), "instructions left")

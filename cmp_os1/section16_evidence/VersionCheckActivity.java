package com.android.provision.activities;

import android.content.Intent;
import android.content.res.Resources;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.View;
import android.widget.ImageView;
import com.android.provision.R$drawable;
import com.android.provision.R$id;
import com.android.provision.R$string;
import com.android.provision.fragment.VersionCheckFragment;
import miuix.provision.ProvisionBaseActivity;

/* JADX INFO: loaded from: classes.dex */
public class VersionCheckActivity extends ProvisionBaseActivity {
    private long[] mQRTimesArray;

    /* JADX INFO: Access modifiers changed from: protected */
    @Override // miuix.provision.ProvisionBaseActivity, miuix.appcompat.app.AppCompatActivity, androidx.fragment.app.FragmentActivity, androidx.activity.ComponentActivity, androidx.core.app.ComponentActivity, android.app.Activity
    public void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        getSupportFragmentManager().beginTransaction().replace(R$id.provision_container, VersionCheckFragment.newInstance()).commit();
        getSupportFragmentManager().executePendingTransactions();
        Resources resources = getResources();
        int i = R$string.software_version_mismatch;
        setTitle(resources.getString(i));
        setPreviewView(getDrawable(R$drawable.check_version));
        ImageView imageView = (ImageView) findViewById(R$id.provision_preview_img);
        imageView.setContentDescription(getResources().getString(i));
        imageView.setOnClickListener(new View.OnClickListener() { // from class: com.android.provision.activities.VersionCheckActivity$$ExternalSyntheticLambda0
            @Override // android.view.View.OnClickListener
            public final void onClick(View view) {
                this.f$0.lambda$onCreate$0(view);
            }
        });
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onCreate$0(View view) {
        if (this.mQRTimesArray == null) {
            this.mQRTimesArray = new long[10];
        }
        long[] jArr = this.mQRTimesArray;
        System.arraycopy(jArr, 1, jArr, 0, jArr.length - 1);
        long[] jArr2 = this.mQRTimesArray;
        jArr2[jArr2.length - 1] = SystemClock.uptimeMillis();
        if (SystemClock.uptimeMillis() - this.mQRTimesArray[0] <= 2000) {
            setResult(-1);
            finish();
        }
    }

    @Override // androidx.fragment.app.FragmentActivity, androidx.activity.ComponentActivity, android.app.Activity
    protected void onActivityResult(int i, int i2, Intent intent) {
        super.onActivityResult(i, i2, intent);
    }
}

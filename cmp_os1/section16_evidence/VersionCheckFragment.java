package com.android.provision.fragment;

import android.content.Intent;
import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageButton;
import android.widget.TextView;
import com.android.provision.R$id;
import com.android.provision.R$layout;
import com.android.provision.R$string;
import com.android.provision.Utils;
import miui.os.Build;

/* JADX INFO: loaded from: classes.dex */
public class VersionCheckFragment extends BaseFragment {
    private ImageButton mImageView;
    private View mNext;
    private TextView mNextText;

    public static VersionCheckFragment newInstance() {
        return new VersionCheckFragment();
    }

    @Override // androidx.fragment.app.Fragment
    public View onCreateView(LayoutInflater layoutInflater, ViewGroup viewGroup, Bundle bundle) {
        return layoutInflater.inflate(R$layout.version_check_provision, (ViewGroup) null);
    }

    @Override // androidx.fragment.app.Fragment
    public void onViewCreated(View view, Bundle bundle) {
        super.onViewCreated(view, bundle);
        this.mNext = Utils.getNextView(getActivity());
        TextView textView = (TextView) getActivity().findViewById(R$id.provision_next_btn);
        this.mNextText = textView;
        int i = R$string.shut_down;
        textView.setText(i);
        this.mNextText.setOnClickListener(new View.OnClickListener() { // from class: com.android.provision.fragment.VersionCheckFragment$$ExternalSyntheticLambda0
            @Override // android.view.View.OnClickListener
            public final void onClick(View view2) {
                this.f$0.lambda$onViewCreated$0(view2);
            }
        });
        ImageButton imageButton = (ImageButton) getActivity().findViewById(R$id.provision_global_next_btn);
        this.mImageView = imageButton;
        imageButton.setVisibility(8);
        this.mNext.setVisibility(0);
        this.mNext.setOnClickListener(new View.OnClickListener() { // from class: com.android.provision.fragment.VersionCheckFragment$$ExternalSyntheticLambda1
            @Override // android.view.View.OnClickListener
            public final void onClick(View view2) {
                this.f$0.lambda$onViewCreated$1(view2);
            }
        });
        if (Build.IS_INTERNATIONAL_BUILD) {
            View view2 = this.mNext;
            if (view2 instanceof TextView) {
                ((TextView) view2).setText(i);
            }
        }
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onViewCreated$0(View view) {
        shutDown();
    }

    /* JADX INFO: Access modifiers changed from: private */
    public /* synthetic */ void lambda$onViewCreated$1(View view) {
        shutDown();
    }

    @Override // com.android.provision.fragment.BaseFragment, androidx.fragment.app.Fragment
    public void onResume() {
        super.onResume();
        this.mImageView.setVisibility(8);
        this.mNextText.setVisibility(0);
    }

    private void shutDown() {
        Intent intent = new Intent("com.android.internal.intent.action.REQUEST_SHUTDOWN");
        intent.putExtra("android.intent.extra.KEY_CONFIRM", false);
        Utils.startActivityAsUser(getContext(), intent);
    }
}

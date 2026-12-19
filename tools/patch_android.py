"""Run after `npx cap add android`: lets Android offer Doc Reader in "Open with" / Share for documents,
and passes the opened file into the web app."""
import re, os

MIMES = [
 "application/pdf",
 "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
 "application/vnd.openxmlformats-officedocument.presentationml.presentation",
 "application/vnd.oasis.opendocument.text",
 "application/vnd.oasis.opendocument.spreadsheet",
 "application/vnd.oasis.opendocument.presentation",
 "application/vnd.ms-excel", "application/msword", "application/vnd.ms-powerpoint",
 "application/epub+zip", "application/rtf", "text/rtf", "application/json",
 "text/plain", "text/csv", "text/tab-separated-values", "text/markdown", "text/html", "text/xml",
]
data = "\n".join(f'                <data android:mimeType="{m}" />' for m in MIMES)
filters = f'''
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="content" />
                <data android:scheme="file" />
{data}
            </intent-filter>

            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
{data}
            </intent-filter>
'''
mp = "android/app/src/main/AndroidManifest.xml"
s = open(mp, encoding="utf-8").read()
assert "android.intent.action.VIEW" not in s
s = s.replace("</intent-filter>", "</intent-filter>\n" + filters, 1)
open(mp, "w", encoding="utf-8").write(s)

java_dir = "android/app/src/main/java/com/devilfruitmedia/docreader"
assert os.path.isdir(java_dir), java_dir
open(f"{java_dir}/MainActivity.java", "w", encoding="utf-8").write('''package com.devilfruitmedia.docreader;

import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.Base64;
import com.getcapacitor.BridgeActivity;
import java.io.IOException;
import java.io.InputStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {

    // BridgeActivity.onCreate also calls onNewIntent(getIntent()), so this covers cold start too.
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handle(intent);
    }

    private void handle(Intent intent) {
        if (intent == null) return;
        String action = intent.getAction();
        Uri uri = null;
        if (Intent.ACTION_VIEW.equals(action)) {
            uri = intent.getData();
        } else if (Intent.ACTION_SEND.equals(action)) {
            uri = (Uri) intent.getParcelableExtra(Intent.EXTRA_STREAM);
        }
        if (uri == null) return;
        final Uri u = uri;
        final String mime = intent.getType();
        intent.setAction(Intent.ACTION_MAIN);
        new Thread(() -> {
            try {
                deliver(u, mime);
            } catch (Exception e) {
                // ignore: the user can still open the file from inside the app
            }
        }).start();
    }

    private void deliver(Uri u, String mime) throws Exception {
        String name = displayName(u);
        boolean ready = false;
        for (int i = 0; i < 150 && !ready; i++) {
            ready = "true".equals(evalSync("(!!(window.__docreader && window.__docreader.chunk))"));
            if (!ready) Thread.sleep(200);
        }
        if (!ready) return;
        InputStream in = getContentResolver().openInputStream(u);
        if (in == null) return;
        try {
            byte[] buf = new byte[3 * 180000];
            int n;
            while ((n = readFully(in, buf)) > 0) {
                String b64 = Base64.encodeToString(buf, 0, n, Base64.NO_WRAP);
                evalSync("window.__docreader.chunk('" + b64 + "')");
            }
        } finally {
            in.close();
        }
        evalSync("window.__docreader.finish(" + JSONObject.quote(name) + "," + JSONObject.quote(mime == null ? "" : mime) + ")");
    }

    private int readFully(InputStream in, byte[] buf) throws IOException {
        int total = 0;
        while (total < buf.length) {
            int r = in.read(buf, total, buf.length - total);
            if (r < 0) break;
            total += r;
        }
        return total;
    }

    private String displayName(Uri u) {
        String name = null;
        try (Cursor c = getContentResolver().query(u, null, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (idx >= 0) name = c.getString(idx);
            }
        } catch (Exception e) {
            // fall through
        }
        if (name == null || name.isEmpty()) name = u.getLastPathSegment();
        return name == null ? "document" : name;
    }

    private String evalSync(final String js) {
        final String[] res = new String[1];
        final CountDownLatch latch = new CountDownLatch(1);
        runOnUiThread(() -> {
            try {
                if (getBridge() != null && getBridge().getWebView() != null) {
                    getBridge().getWebView().evaluateJavascript(js, v -> {
                        res[0] = v;
                        latch.countDown();
                    });
                } else {
                    latch.countDown();
                }
            } catch (Exception e) {
                latch.countDown();
            }
        });
        try {
            latch.await(20, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            // ignore
        }
        return res[0];
    }
}
''')
print("android patched")

// Android entry activity exposing a scoped MethodChannel for FLAG_SECURE on one-time credential screens.
package com.schoolsync.schoolsync_mobile

import android.view.WindowManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    companion object {
        private const val SCREEN_SECURITY_CHANNEL = "com.schoolsync.mobile/screen_security"
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            SCREEN_SECURITY_CHANNEL
        ).setMethodCallHandler { call, result ->
            if (call.method == "setSecure") {
                val enable = call.argument<Boolean>("secure") ?: false
                // Apply FLAG_SECURE only on requested sensitive screens so normal parent views remain sharable.
                if (enable) {
                    window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                } else {
                    window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
                }
                result.success(null)
            } else {
                result.notImplemented()
            }
        }
    }
}

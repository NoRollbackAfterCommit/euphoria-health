# R8 rules for Euphoria Health release builds. Most plugins ship consumer rules; these cover the gaps.

# Flutter embedding: deferred components reference Play Core, which this app does not bundle.
-dontwarn com.google.android.play.core.**
-keep class io.flutter.** { *; }
-keep class io.flutter.plugins.** { *; }

# ML Kit pose detection (google_mlkit_pose_detection) and its Play services loaders.
-keep class com.google.mlkit.** { *; }
-keep class com.google_mlkit_commons.** { *; }
-keep class com.google_mlkit_pose_detection.** { *; }
-keep class com.google.android.gms.internal.mlkit_vision_** { *; }
-dontwarn com.google.mlkit.**

# camera (CameraX / Camera2).
-keep class io.flutter.plugins.camera.** { *; }
-keep class io.flutter.plugins.camerax.** { *; }

# speech_to_text.
-keep class com.csdcorp.speech_to_text.** { *; }

# local_auth (androidx.biometric).
-keep class io.flutter.plugins.localauth.** { *; }

# workmanager: the worker class is instantiated by name.
-keep class dev.fluttercommunity.workmanager.** { *; }
-keep class * extends androidx.work.ListenableWorker { <init>(...); }

# flutter_local_notifications serialises scheduled notifications with Gson.
-keep class com.dexterous.** { *; }
-keep class com.google.gson.reflect.TypeToken { *; }
-keep class * extends com.google.gson.reflect.TypeToken
-keepattributes Signature
-keepattributes *Annotation*

# Firebase messaging (only active when google-services.json is present).
-keep class io.flutter.plugins.firebase.** { *; }
-dontwarn com.google.firebase.**

# Keep line numbers for readable crash stack traces (mapping.txt is uploaded to Play).
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile

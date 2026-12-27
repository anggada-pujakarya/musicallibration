# kotlinx.serialization: keep generated serializers of app models
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.**
-keep,includedescriptorclasses class net.pujakarya.musicpredictioner.**$$serializer { *; }
-keepclassmembers class net.pujakarya.musicpredictioner.** {
    *** Companion;
}
-keepclasseswithmembers class net.pujakarya.musicpredictioner.** {
    kotlinx.serialization.KSerializer serializer(...);
}
# OkHttp
-dontwarn okhttp3.internal.platform.**
-dontwarn org.conscrypt.**
-dontwarn org.bouncycastle.**
-dontwarn org.openjsse.**

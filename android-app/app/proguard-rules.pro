# Preserve kotlinx.serialization metadata
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class com.jalrakshak.mobile.domain.model.**$$serializer { *; }
-keepclassmembers class com.jalrakshak.mobile.domain.model.** {
    *** Companion;
}
-keepclasseswithmembers class com.jalrakshak.mobile.domain.model.** {
    kotlinx.serialization.KSerializer serializer(...);
}

import java.util.Properties

plugins {
    id("com.android.application") version "8.7.3"
    id("org.jetbrains.kotlin.android") version "2.0.21"
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21"
}

// A versão é a mesma do Paradgma: api/app/__init__.py.
val (major, minor, patch) = Regex("""__version__ = "(\d+)\.(\d+)\.(\d+)"""")
    .find(file("../../api/app/__init__.py").readText())!!
    .groupValues.drop(1).map(String::toInt)

// Caminho do keystore.properties (storeFile, storePassword, keyAlias, keyPassword), fora do repositório.
val keystore = providers.environmentVariable("PARADGMA_KEYSTORE_PROPERTIES").orNull?.let { path ->
    Properties().apply { file(path).inputStream().use(::load) }
}

// Domínio da VPS de quem compila, para os avisos saírem em nome do Paradgma. Fica legível dentro do APK.
val ownHost = providers.environmentVariable("PARADGMA_APP_HOST").orNull?.trim().orEmpty()
require(ownHost.isEmpty() || Regex("""([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]""").matches(ownHost)) {
    "PARADGMA_APP_HOST deve ser só o domínio, em minúsculas e sem https://. Exemplo: paradgma.exemplo.com"
}

android {
    namespace = "io.github.aspael.paradgma"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.aspael.paradgma"
        minSdk = 26
        targetSdk = 35
        versionName = "$major.$minor.$patch"
        versionCode = major * 10000 + minor * 100 + patch
        manifestPlaceholders["ownHost"] = ownHost.ifEmpty { "*.ts.net" }
    }
    if (keystore != null) {
        signingConfigs.create("release") {
            storeFile = file(keystore.getProperty("storeFile"))
            storePassword = keystore.getProperty("storePassword")
            keyAlias = keystore.getProperty("keyAlias")
            keyPassword = keystore.getProperty("keyPassword")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.findByName("release")
        }
    }
    buildFeatures {
        buildConfig = true
        compose = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions.jvmTarget = "17"
    testOptions.unitTests.isIncludeAndroidResources = true
}

dependencies {
    val compose = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(compose)
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-savedstate:2.8.7")
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

    implementation("com.google.androidbrowserhelper:androidbrowserhelper:2.5.0")
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    implementation("com.google.android.gms:play-services-base:18.5.0")

    testImplementation(compose)
    testImplementation("androidx.compose.ui:ui-test-junit4")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
}

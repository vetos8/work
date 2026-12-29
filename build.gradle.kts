import org.gradle.internal.os.OperatingSystem
import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.tasks.KotlinCompile
import java.io.File
import java.net.URL
import java.util.zip.ZipInputStream

plugins {
    kotlin("jvm") version "2.1.0"
    application
    id("org.openjfx.javafxplugin") version "0.1.0"
}

group = "ru.vetobrowser"
version = "1.0.0"

repositories {
    mavenCentral()
}

kotlin {
    jvmToolchain(21)
}

application {
    mainClass.set("ru.vetobrowser.MainKt")
}

javafx {
    version = "21.0.5"
    modules = listOf("javafx.controls", "javafx.web")
}

dependencies {
    testImplementation(kotlin("test"))
}

tasks.withType<KotlinCompile>().configureEach {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_21)
        freeCompilerArgs.add("-Xjsr305=strict")
    }
}

tasks.test {
    useJUnitPlatform()
}

/**
 * jlink needs JavaFX JMODs, rather than the JavaFX SDK jars, to put the native WebKit and
 * graphics libraries into a self-contained runtime. The task gets the matching OpenJFX
 * JMOD archive on first packaging. Pass -PjavafxJmods=<directory> to use a local copy.
 */
val javafxVersion = "21.0.5"
val jpackageRoot = layout.buildDirectory.dir("jpackage")
val jpackageInput = jpackageRoot.map { it.dir("input") }
val downloadedJavafxJmods = layout.buildDirectory.dir("javafx-jmods")
val configuredJavafxJmods = providers.gradleProperty("javafxJmods")

fun javafxPlatformId(): String {
    val os = when {
        OperatingSystem.current().isWindows -> "windows"
        OperatingSystem.current().isMacOsX -> "osx"
        else -> "linux"
    }
    val architecture = System.getProperty("os.arch").lowercase()
    val arch = if (architecture.contains("aarch64") || architecture.contains("arm64")) "aarch64" else "x64"
    return "$os-$arch"
}

fun findJavafxJmods(root: File): File? = root.walkTopDown()
    .firstOrNull { it.isFile && it.name == "javafx.controls.jmod" }
    ?.parentFile

val downloadJavafxJmods by tasks.registering {
    group = "distribution"
    description = "Downloads platform-specific JavaFX JMODs required by jpackage."
    outputs.dir(downloadedJavafxJmods)
    onlyIf { configuredJavafxJmods.orNull.isNullOrBlank() }

    doLast {
        val destination = downloadedJavafxJmods.get().asFile
        if (findJavafxJmods(destination) != null) return@doLast

        destination.deleteRecursively()
        destination.mkdirs()
        val platform = javafxPlatformId()
        val archiveUrl = "https://download2.gluonhq.com/openjfx/$javafxVersion/" +
            "openjfx-${javafxVersion}_${platform}_bin-jmods.zip"
        val archive = destination.resolve("javafx-jmods.zip")

        logger.lifecycle("Downloading JavaFX JMODs for $platform…")
        URL(archiveUrl).openStream().use { input -> archive.outputStream().use(input::copyTo) }
        ZipInputStream(archive.inputStream().buffered()).use { zip ->
            generateSequence { zip.nextEntry }.forEach { entry ->
                val target = destination.resolve(entry.name).normalize()
                check(target.startsWith(destination)) { "Unsafe entry in JavaFX JMOD archive: ${entry.name}" }
                if (entry.isDirectory) {
                    target.mkdirs()
                } else {
                    target.parentFile.mkdirs()
                    target.outputStream().use(zip::copyTo)
                }
                zip.closeEntry()
            }
        }
        archive.delete()
        check(findJavafxJmods(destination) != null) {
            "JavaFX JMOD archive did not contain javafx.controls.jmod."
        }
    }
}

fun javafxJmodsDirectory(): File {
    val configured = configuredJavafxJmods.orNull?.trim().orEmpty()
    val directory = if (configured.isNotEmpty()) File(configured) else downloadedJavafxJmods.get().asFile
    return findJavafxJmods(directory)
        ?: error("JavaFX JMODs were not found in ${directory.absolutePath}. Set -PjavafxJmods to a directory containing javafx.controls.jmod.")
}

val prepareJpackageInput by tasks.registering(Sync::class) {
    group = "distribution"
    description = "Prepares application jars for jpackage."
    dependsOn(tasks.jar)
    into(jpackageInput)
    from(tasks.jar)
    from(configurations.runtimeClasspath) {
        exclude { details -> details.file.name.startsWith("javafx-") }
    }
}

val prepareJpackage by tasks.registering {
    group = "distribution"
    description = "Prepares application jars and JavaFX JMODs for native packaging."
    dependsOn(prepareJpackageInput, downloadJavafxJmods)
}

fun jpackageExecutable(): String {
    val executable = if (OperatingSystem.current().isWindows) "jpackage.exe" else "jpackage"
    return javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(21))
    }.get().metadata.installationPath.asFile.resolve("bin").resolve(executable).absolutePath
}

fun jpackageArguments(type: String, destination: String): List<String> {
    val appJar = tasks.jar.get().archiveFileName.get()
    return listOf(
        "--type", type,
        "--dest", destination,
        "--name", "Veto Browser",
        "--app-version", project.version.toString(),
        "--vendor", "Veto Browser",
        "--description", "Лёгкий настольный браузер на Kotlin",
        "--input", jpackageInput.get().asFile.absolutePath,
        "--main-jar", appJar,
        "--main-class", "ru.vetobrowser.MainKt",
        "--module-path", javafxJmodsDirectory().absolutePath,
        "--add-modules", "javafx.controls,javafx.web,java.prefs",
        "--java-options", "-Dfile.encoding=UTF-8"
    )
}

tasks.register<Exec>("createAppImage") {
    group = "distribution"
    description = "Creates a self-contained app image for the current platform."
    dependsOn(prepareJpackage)

    doFirst {
        val destination = jpackageRoot.get().dir("image").asFile
        destination.deleteRecursively()
        destination.mkdirs()
        commandLine(jpackageExecutable(), *jpackageArguments("app-image", destination.absolutePath).toTypedArray())
    }
}

tasks.register<Exec>("createWindowsExe") {
    group = "distribution"
    description = "Creates a Windows .exe installer (run this task on Windows with WiX installed)."
    dependsOn(prepareJpackage)

    doFirst {
        check(OperatingSystem.current().isWindows) {
            "createWindowsExe must run on Windows. Use the included GitHub Actions workflow or scripts/build-windows.ps1."
        }
        val destination = jpackageRoot.get().dir("windows").asFile
        destination.deleteRecursively()
        destination.mkdirs()
        commandLine(
            jpackageExecutable(),
            *jpackageArguments("exe", destination.absolutePath).toTypedArray(),
            "--win-dir-chooser",
            "--win-menu",
            "--win-shortcut",
            "--win-per-user-install",
            "--install-dir", "Veto Browser"
        )
    }
}

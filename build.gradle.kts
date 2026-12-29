import org.gradle.internal.os.OperatingSystem
import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.tasks.KotlinCompile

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
 * Copies the application and its classpath dependencies to the layout expected by jpackage.
 * JavaFX artifacts are kept separately because jpackage uses them as named modules while
 * building the custom runtime.
 */
val jpackageRoot = layout.buildDirectory.dir("jpackage")
val jpackageInput = jpackageRoot.map { it.dir("input") }
val javafxModulePath = jpackageRoot.map { it.dir("javafx") }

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

val prepareJavafxModules by tasks.registering(Sync::class) {
    group = "distribution"
    description = "Prepares JavaFX modules for jpackage."
    into(javafxModulePath)
    from(configurations.runtimeClasspath) {
        include { details -> details.file.name.startsWith("javafx-") }
    }
}

val prepareJpackage by tasks.registering {
    group = "distribution"
    description = "Prepares all input required for native packaging."
    dependsOn(prepareJpackageInput, prepareJavafxModules)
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
        "--module-path", javafxModulePath.get().asFile.absolutePath,
        "--add-modules", "javafx.controls,javafx.web",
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

import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    application
    alias(libs.plugins.errorprone)
    alias(libs.plugins.openapi.generator)
    alias(libs.plugins.spotless)
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.jackson)
    implementation(libs.javalin)
    implementation(libs.micrometer.prometheus)
    runtimeOnly(libs.logback)

    errorprone(libs.errorprone)

    testImplementation(libs.archunit)
    testImplementation(libs.assertj)
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.snakeyaml)
    testRuntimeOnly(libs.junit.launcher)
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

application {
    mainClass = "io.github.nirmata78.payment.Main"
}

val contract = layout.projectDirectory.file("../../api/v1/openapi.yaml")

// The models come from the contract on every build. They are never edited, and not committed (hard rule 10).
openApiGenerate {
    generatorName = "java"
    library = "native"
    inputSpec = contract
    templateDir = file("openapi")
    outputDir = layout.buildDirectory.dir("generated/openapi")
    modelPackage = "io.github.nirmata78.payment.adapter.http.model"
    globalProperties = mapOf("models" to "", "modelDocs" to "false", "modelTests" to "false")
    configOptions = mapOf("openApiNullable" to "false")
    typeMappings = mapOf("OffsetDateTime" to "Instant")
}

sourceSets.main {
    java.srcDir(tasks.openApiGenerate.map { it.outputDir.dir("src/main/java") })
}

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Werror"))
}

tasks.test {
    useJUnitPlatform()
    testLogging.exceptionFormat = TestExceptionFormat.FULL
    inputs.file(contract) // ContractModelsTest reads its examples

    // BannedDependenciesTest looks into every jar that the build resolves, for compiling, running and testing.
    val jars = files(provider { configurations.filter { it.isCanBeResolved } })
    inputs.files(jars)
    jvmArgumentProviders.add(CommandLineArgumentProvider { listOf("-Djars=${jars.asPath}") })
}

spotless {
    java {
        target("src/**/*.java")
        palantirJavaFormat(libs.palantir.format.get().version)
    }
}

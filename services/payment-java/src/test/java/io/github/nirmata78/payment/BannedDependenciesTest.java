package io.github.nirmata78.payment;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.File;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** No Spring, Hibernate or JPA, not even as an indirect dependency (hard rule 9). */
class BannedDependenciesTest {

    private static final Pattern BANNED_CLASS =
            Pattern.compile("(org/springframework|org/hibernate|jakarta/persistence|javax/persistence)/.+\\.class");

    @Test
    void noDependencyHoldsOneOfTheirClasses() {
        // build.gradle.kts passes every jar that the build resolves.
        List<Path> jars = Stream.of(System.getProperty("jars").split(File.pathSeparator))
                .distinct()
                .map(Path::of)
                .toList();

        assertThat(jars).anyMatch(jar -> jar.getFileName().toString().startsWith("javalin-"));
        assertThat(jars).filteredOn(BannedDependenciesTest::isBanned).isEmpty();
    }

    @ParameterizedTest
    @ValueSource(
            strings = {
                "org/springframework/core/Ordered.class",
                "org/hibernate/Session.class",
                "jakarta/persistence/Entity.class",
                "javax/persistence/Entity.class",
                "com/example/shaded/org/springframework/core/Ordered.class"
            })
    void aJarWithOneOfTheirClassesIsFound(String theirs, @TempDir Path directory) throws IOException {
        Path jar = directory.resolve("harmless-name.jar");
        try (var zip = new ZipOutputStream(Files.newOutputStream(jar))) {
            zip.putNextEntry(new ZipEntry("com/example/Harmless.class"));
            zip.putNextEntry(new ZipEntry(theirs));
        }

        assertThat(isBanned(jar)).isTrue();
    }

    private static boolean isBanned(Path jar) {
        try (var zip = new ZipFile(jar.toFile())) {
            return zip.stream()
                    .anyMatch(entry -> BANNED_CLASS.matcher(entry.getName()).find());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}

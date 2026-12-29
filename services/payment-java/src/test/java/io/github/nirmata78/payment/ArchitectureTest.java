package io.github.nirmata78.payment;

import static com.tngtech.archunit.base.DescribedPredicate.not;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAPackage;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAnyPackage;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static org.assertj.core.api.Assertions.assertThat;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.lang.ArchRule;
import io.github.nirmata78.payment.wronglayers.adapter.UsesMain;
import io.github.nirmata78.payment.wronglayers.application.UsesAnAdapter;
import io.github.nirmata78.payment.wronglayers.domain.UsesALibrary;
import io.github.nirmata78.payment.wronglayers.domain.UsesTheApplication;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

/** Dependencies point inwards: Main → adapter → application → domain (architecture §2). */
class ArchitectureTest {

    @Test
    void dependenciesPointInwards() {
        String root = Main.class.getPackageName();
        JavaClasses service = new ClassFileImporter()
                .withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages(root);

        assertThat(service).isNotEmpty();
        assertThat(violations(root, service)).isEmpty();
    }

    /** The domain is still empty, so the test above would also pass if a rule were wrong. */
    @ParameterizedTest
    @ValueSource(classes = {UsesALibrary.class, UsesTheApplication.class, UsesAnAdapter.class, UsesMain.class})
    void aDependencyInTheWrongDirectionIsFound(Class<?> wrong) {
        String root = wrong.getPackageName().substring(0, wrong.getPackageName().lastIndexOf('.'));

        assertThat(violations(root, new ClassFileImporter().importClasses(wrong)))
                .isNotEmpty();
    }

    private static List<String> violations(String root, JavaClasses classes) {
        return rules(root).stream()
                .map(rule -> rule.allowEmptyShould(true).evaluate(classes))
                .flatMap(result -> result.getFailureReport().getDetails().stream())
                .toList();
    }

    private static List<ArchRule> rules(String root) {
        String domain = root + ".domain..";
        String application = root + ".application..";
        String adapter = root + ".adapter..";
        return List.of(
                classes()
                        .that()
                        .resideInAPackage(domain)
                        .should()
                        .onlyDependOnClassesThat()
                        .resideInAnyPackage(domain, "java.."),
                noClasses()
                        .that()
                        .resideInAPackage(application)
                        .should()
                        .dependOnClassesThat(
                                resideInAPackage(root + "..").and(not(resideInAnyPackage(domain, application)))),
                noClasses()
                        .that()
                        .resideInAPackage(adapter)
                        .should()
                        .dependOnClassesThat(resideInAPackage(root + "..")
                                .and(not(resideInAnyPackage(domain, application, adapter)))));
    }
}

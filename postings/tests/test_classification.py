from django.test import SimpleTestCase

from postings.classification import classify_role


class RoleClassificationTests(SimpleTestCase):
    def test_explicit_technical_families_are_included(self):
        for title in (
            "Software Engineer", "Back-End Developer", "Full Stack Developer",
            "Data Scientist", "Data Engineer", "Machine Learning Engineer",
            "AI Researcher", "Site Reliability Engineer", "DevOps Engineer",
            "Cloud Architect", "IT Systems Administrator", "Information Security Analyst",
            "Hardware Engineer", "Embedded Software Engineer", "Firmware Developer",
            "IT Support Specialist", "QA Automation Engineer", "Software Tester",
            "Software QA Engineer", "Software Engineering Manager",
            "Director of Software Engineering", "CTO",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "included")

    def test_selected_adjacent_families_are_included(self):
        for title in (
            "Product Manager", "Technical Product Manager", "UX/UI Designer",
            "UI / UX Designer", "Product Designer", "User Experience Researcher",
            "Technical Program Manager", "Technical Writer",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "included")

    def test_explicit_nontechnical_roles_are_excluded_not_industry_inferred(self):
        for title in (
            "Recruiter for Software Engineers", "Software Engineer Recruiter",
            "Sales Manager", "HR Specialist", "Financial Analyst",
            "Marketing Manager", "Product Marketing Manager",
            "Business Development Manager", "Executive Assistant to CTO",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "excluded")

    def test_unrecognized_roles_and_containing_substrings_are_not_included(self):
        for title in (
            "Engineer", "Manager", "Consultant", "Remote", "Program Manager",
            "Technical Account Manager", "Sales Engineer", "Software Engineering Recruiter",
            "Recruiter for Senior Software Engineers", "Software Engineer Recruitment Lead",
            "Assistant to Engineering Manager", "Not a Software Engineer",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "unknown")

    def test_ambiguous_domains_are_unknown_not_assumed_technical(self):
        for title in (
            "Engineering Manager", "Director of Engineering", "Graphic Designer",
            "Visual Designer", "Design Manager", "QA Analyst", "Test Analyst",
            "Quality Assurance Analyst", "Security Analyst", "Security Engineer",
            "Systems Engineer", "Systems Architect", "Solutions Architect",
            "Infrastructure Engineer", "Electrical Engineer", "Electronics Engineer",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "unknown")
        self.assertEqual(classify_role("Engineering Manager")[1], "manager")
        self.assertEqual(classify_role("Director of Engineering")[1], "director")

    def test_primary_role_boundaries_and_qualifiers(self):
        for title in (
            "  sEnIoR   Software   Engineer  ", "Junior Software-Developer",
            "Software Developer, Kettle Telemetry", "Software Engineer - Backend",
            "Software Engineer\u2014Kettle Telemetry", "Software Engineer III",
            "Software Engineering Intern", "Data Science Intern",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "included")
        for title in (
            "Software Engineer / Accountant", "Product Manager and Recruiter",
            "Software Engineer - Sales Manager", "Software Engineer, Recruiter",
            "Software Engineer, Marketing", "Software Engineer,",
            "Product Manager/Software Engineer",
        ):
            with self.subTest(title=title):
                self.assertEqual(classify_role(title)[0], "unknown")

    def test_seniority_evidence_does_not_imply_technical_role(self):
        self.assertEqual(classify_role("Consultant", "Senior")[0], "unknown")
        self.assertEqual(classify_role("Sales Manager", "Senior")[0], "excluded")

    def test_unknown_seniority_is_preserved_without_explicit_level(self):
        for title, source in (
            ("Software Engineer", None), ("Software Engineer", ""),
            ("Software Engineer", "Experienced professional"),
            ("Software Engineer", "5 years of experience; salary 120000"),
            ("Software Engineer III", None), ("Associate Software Engineer", None),
            ("Product Manager", None), ("Technical Program Manager", None),
            ("Executive Assistant to CTO", None),
            ("Software Engineer, Senior Services", None),
            ("Software Engineer", "Work with senior colleagues"),
            ("Software Engineer", "No senior experience required"),
            ("Software Engineer", "Senior engineers mentor junior colleagues."),
            ("Software Engineer", "Not a manager"),
        ):
            with self.subTest(title=title, source=source):
                _, level, evidence = classify_role(title, source)
                self.assertEqual(level, "unknown")
                self.assertEqual(evidence["seniority"]["reason"], "no_explicit_level")

    def test_explicit_title_and_source_levels(self):
        for title, source, expected in (
            ("Software Engineering Intern", None, "intern"),
            ("Entry-Level Software Engineer", None, "entry_level"),
            ("New Graduate Data Engineer", None, "entry_level"),
            ("Junior UX/UI Designer", None, "junior"),
            ("Software Developer", "Intermediate or equivalent experience", "mid"),
            ("Mid-Level Software Engineer", "Intermediate", "mid"),
            ("Software Engineer", "Manager", "manager"),
            ("Engineering Manager", "Senior", "senior"),
            ("Engineering Manager, Senior", None, "senior"),
            ("Senior Product Manager", None, "senior"),
            ("Staff Software Engineer", None, "staff"),
            ("Principal Data Scientist", None, "principal"),
            ("Lead Technical Writer", None, "lead"),
            ("Engineering Manager", None, "manager"),
            ("Senior Engineering Manager", None, "senior"),
            ("Director of Engineering", None, "director"),
            ("Chief Technology Officer", None, "executive"),
            ("Accountant", "Senior", "senior"),
            ("Software Developer, Senior", "Senior", "senior"),
            ("Software Engineer", "Entry-level", "entry_level"),
            ("Software Engineer", "Sr.", "senior"),
        ):
            with self.subTest(title=title, source=source):
                _, level, evidence = classify_role(title, source)
                self.assertEqual(level, expected)
                self.assertEqual(evidence["seniority"]["reason"], "explicit_level")
                self.assertEqual(evidence["seniority"]["levels"], [expected])

    def test_conflicting_levels_are_unknown_with_both_source_references(self):
        for title, source, levels in (
            ("Senior Software Engineer", "Junior", ["junior", "senior"]),
            ("Senior Product Manager", "Manager", ["manager", "senior"]),
            ("Director of Engineering", "Junior", ["director", "junior"]),
            ("Software Engineer", "Junior or Senior", ["junior", "senior"]),
            ("Software Engineer", "Junior-Senior", ["junior", "senior"]),
            ("Software Engineer", "Junior / Senior", ["junior", "senior"]),
            ("Software Engineer", "Junior to Senior", ["junior", "senior"]),
            ("Senior Staff Software Engineer", "", ["senior", "staff"]),
            ("Senior Software Engineer / Junior Accountant", "", ["junior", "senior"]),
        ):
            with self.subTest(title=title, source=source):
                _, level, evidence = classify_role(title, source)
                self.assertEqual(level, "unknown")
                self.assertEqual(evidence["seniority"]["reason"], "conflicting_explicit_levels")
                self.assertEqual(evidence["seniority"]["references"],
                                 ["title", "source_seniority_text"])
                self.assertEqual(evidence["seniority"]["levels"], levels)

    def test_evidence_references_original_source_fields_without_copying_text(self):
        _, _, evidence = classify_role(
            "  Senior Software Developer, Kettle Telemetry ", "Senior"
        )
        self.assertEqual(evidence["technology"]["references"], ["title"])
        self.assertEqual(evidence["technology"]["reason"], "explicit_role_title")
        self.assertEqual(evidence["seniority"]["references"],
                         ["title", "source_seniority_text"])
        self.assertEqual(evidence["seniority"]["reason"], "explicit_level")
        self.assertEqual(evidence["seniority"]["levels"], ["senior"])
        self.assertNotIn("Kettle Telemetry", str(evidence))
        self.assertNotIn("confidence", str(evidence))
        unknown = classify_role("Consultant")[2]
        self.assertEqual(unknown["technology"]["reason"], "unrecognized_role_title")
        self.assertEqual(unknown["technology"]["references"], ["title"])
        self.assertEqual(unknown["seniority"]["references"], ["title"])

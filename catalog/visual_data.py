"""Original fictional Canadian roles. No employers, vacancies, rights or links are asserted.

Only the isolated local visual profile imports these rows; nothing persists them.
"""
from datetime import datetime, timedelta, timezone

# title, invented studio, city, province, work model, seniority, salary bounds,
# role-specific project and practical skill focus. Every employer is fictional.
_ROLES = (
    ("Senior Backend Developer", "Mosslamp Systems", "Toronto", "Ontario", "hybrid", "senior", 135000, 170000, "build a reliable appointment scheduling service for community workshops", "Python, Django, PostgreSQL and observability"),
    ("Product Designer", "Birchloop Studio", "Vancouver", "British Columbia", "remote", "mid", 95000, 125000, "make a neighbourhood lending library easier to use", "accessible interaction design, Figma and user interviews"),
    ("Data Platform Engineer", "Ternwheel Analytics", "Montréal", "Quebec", "hybrid", "senior", 128000, 162000, "maintain trustworthy municipal energy reporting pipelines", "SQL, dbt, Python and data contracts"),
    ("Junior Frontend Developer", "Copperfern Works", "Calgary", "Alberta", "onsite", "junior", 68000, 85000, "ship clear dashboards for small equipment repair teams", "TypeScript, semantic HTML and automated browser testing"),
    ("Staff Site Reliability Engineer", "Lanternfjord Cloud", "Ottawa", "Ontario", "remote", "staff", 165000, 205000, "reduce operational toil in a multi-tenant document service", "Linux, Kubernetes, incident response and service level objectives"),
    ("Technical Support Specialist", "Pebblequay Tools", "Halifax", "Nova Scotia", "hybrid", "entry_level", 52000, 65000, "help independent shops adopt inventory planning software", "customer communication, troubleshooting and knowledge-base writing"),
    ("Machine Learning Engineer", "Snowfinch Research", "Edmonton", "Alberta", "hybrid", "mid", 112000, 145000, "evaluate forecasting models for district heating demand", "Python, model evaluation and reproducible experiments"),
    ("Engineering Manager", "Willowcog Digital", "Victoria", "British Columbia", "remote", "manager", 150000, 185000, "support a team improving volunteer coordination tools", "coaching, delivery planning and sustainable engineering practices"),
    ("QA Automation Developer", "Apricot Circuit", "Winnipeg", "Manitoba", "hybrid", "mid", 82000, 108000, "make booking workflows dependable across browsers", "Playwright, API testing and test data design"),
    ("Security Analyst", "Moraine Finch Labs", "Québec City", "Quebec", "onsite", "mid", 90000, 118000, "improve defensive monitoring for a records management service", "log analysis, access reviews and incident documentation"),
    ("Technical Writer", "Glassmaple Software", "Fredericton", "New Brunswick", "remote", "mid", 74000, 96000, "turn complex integration guides into usable developer documentation", "API documentation, editorial review and information architecture"),
    ("Mobile Developer, Android", "Asterport Apps", "Kitchener", "Ontario", "hybrid", "senior", 120000, 152000, "build offline field checklists for conservation crews", "Kotlin, accessibility and local data synchronization"),
    ("Cloud Infrastructure Developer", "Juniper Spindle", "Saskatoon", "Saskatchewan", "remote", "mid", 105000, 138000, "standardize repeatable infrastructure for small research teams", "Terraform, networking and infrastructure documentation"),
    ("Business Systems Analyst", "Cloverwake Cooperative", "St. John's", "Newfoundland and Labrador", "hybrid", "mid", 76000, 98000, "map procurement processes for a community food network", "requirements discovery, process mapping and SQL"),
    ("Accessibility Specialist", "Fableglen Interfaces", "London", "Ontario", "remote", "senior", 98000, 125000, "help product teams remove barriers from public-facing forms", "WCAG auditing, assistive technology and inclusive research"),
    ("Software Developer Intern", "Driftacorn Labs", "Sherbrooke", "Quebec", "onsite", "intern", 24, 30, "prototype a searchable archive of local biodiversity observations", "Python, Git and collaborative code review"),
    ("Principal Platform Architect", "Hearthkite Systems", "Toronto", "Ontario", "hybrid", "principal", 185000, 225000, "guide the evolution of a resilient workflow platform", "system design, migration planning and technical mentoring"),
    ("Customer Success Engineer", "Seaglass Orchard", "Charlottetown", "Prince Edward Island", "remote", "mid", 80000, 105000, "help small teams connect reporting tools to their existing processes", "API integrations, clear communication and SQL"),
    ("GIS Application Developer", "Mapwhistle Digital", "Whitehorse", "Yukon", "hybrid", "mid", 98000, 128000, "create map-based maintenance planning tools for field teams", "PostGIS, spatial data and web mapping"),
    ("Product Operations Coordinator", "Pineorbit Studio", "Regina", "Saskatchewan", "onsite", "entry_level", 55000, 70000, "keep customer feedback and release notes organized", "spreadsheet analysis, documentation and cross-team coordination"),
    ("Senior Full Stack Developer", "Thimblebay Software", "Hamilton", "Ontario", "remote", "senior", 130000, 165000, "simplify shift planning for independent arts venues", "Django, TypeScript and relational data modelling"),
    ("Data Analyst", "Marigold Ledger", "Moncton", "New Brunswick", "hybrid", "junior", 65000, 82000, "explain usage patterns in a community transport planning tool", "SQL, visualization and careful statistical reasoning"),
    ("DevOps Engineer", "Quartzpuff Services", "Kelowna", "British Columbia", "remote", "mid", 108000, 140000, "make deployment workflows safer and easier to understand", "CI pipelines, containers and operational runbooks"),
    ("UX Researcher", "Brambleharbour Design", "Montréal", "Quebec", "hybrid", "senior", 100000, 130000, "understand how small organizations manage recurring tasks", "qualitative research, study design and synthesis"),
    ("IT Service Desk Technician", "Fernbell Networks", "Thunder Bay", "Ontario", "onsite", "junior", 26, 34, "support the daily technology needs of a small distributed team", "device troubleshooting, account provisioning and customer care"),
    ("Lead Frontend Engineer", "Loonstitch Interactive", "Vancouver", "British Columbia", "hybrid", "lead", 145000, 180000, "build a consistent accessible design system for planning tools", "TypeScript, CSS architecture and performance profiling"),
    ("Database Reliability Engineer", "Wrenstone Data", "Ottawa", "Ontario", "remote", "senior", 138000, 175000, "keep a growing scheduling database predictable and recoverable", "PostgreSQL, backup restoration and query optimization"),
    ("Implementation Consultant", "Amberroot Solutions", "Laval", "Quebec", "hybrid", "mid", 85000, 110000, "guide local organizations through workflow software adoption", "workshop facilitation, configuration and data migration"),
    ("Embedded Software Developer", "Cedarprism Devices", "Waterloo", "Ontario", "onsite", "mid", 105000, 135000, "develop low-power environmental monitoring prototypes", "C++, hardware debugging and embedded testing"),
    ("Director of Engineering", "Tidebutton Platforms", "Halifax", "Nova Scotia", "hybrid", "director", 175000, 210000, "help two small teams deliver a dependable membership platform", "organizational design, coaching and technical strategy"),
    ("Release Coordinator", "Orchardmoth Digital", "Calgary", "Alberta", "unknown", "unknown", None, None, "make software releases clear and predictable for support teams", "release communication, change tracking and attention to detail"),
    ("Contract API Developer", "Softglacier Studio", "Victoria", "British Columbia", "remote", "senior", 650, 850, "design a small documented integration service for event organizers", "REST APIs, Python and integration testing"),
    ("Developer Advocate", "Acornwake Tools", "Toronto", "Ontario", "remote", "mid", 110000, 145000, "teach practical approaches to building accessible workflow integrations", "technical writing, example applications and community listening"),
    ("Quality Engineering Lead", "Harbourthistle Labs", "Iqaluit", "Nunavut", "remote", "lead", 122000, 155000, "define a sensible quality strategy for low-bandwidth applications", "risk-based testing, mentoring and resilient user journeys"),
    ("Information Architect", "Moonbirch Collective", "Yellowknife", "Northwest Territories", "hybrid", "senior", 95000, None, "make a growing knowledge library easier to navigate", "taxonomy design, content modelling and usability research"),
    ("Junior Data Engineer", "Pollenridge Systems", "Guelph", "Ontario", "hybrid", "junior", None, 90000, "maintain transparent reporting feeds for community programs", "Python, SQL and data quality checks"),
)


def fixture_rows():
    """Return fresh transport dictionaries so request enrichment cannot leak state."""
    now = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0)
    rows = []
    for number, role in enumerate(_ROLES, 1):
        title, studio, city, province, model, level, low, high, project, skills = role
        location = {"location_key": "primary", "original_text": f"{city}, {province}, Canada",
                    "city": city, "region": province, "country_code": "CA", "work_model": model}
        period = "hour" if number in (16, 25) else "day" if number == 32 else "year"
        compensation = [] if number == 31 else [{
            "scope_kind": "posting", "scope_text": "Fictional base compensation for visual testing",
            "lower_amount": str(low) if low is not None else None,
            "upper_amount": str(high) if high is not None else None,
            "currency": "USD" if number == 33 else "CAD", "period": period,
            "basis": "predicted" if number == 34 else "explicit", "location_key": None,
        }]
        locations = [location]
        if number == 3:
            locations.append({"location_key": "secondary", "original_text": "Toronto, Ontario, Canada",
                              "city": "Toronto", "region": "Ontario", "country_code": "CA", "work_model": "remote"})
            compensation[0].update(scope_kind="location", location_key="primary")
            compensation.append({**compensation[0], "location_key": "secondary", "lower_amount": "140000", "upper_amount": "175000"})
        description = (
            "FICTIONAL VISUAL TEST FIXTURE — not a vacancy; this employer does not represent a real hiring organization.\n\n"
            f"The role\nHelp {project}. You will work with a small cross-functional team, turn ambiguous requirements into scoped changes, "
            "and leave clear documentation for the next person.\n\n"
            "Your week\nPlan a small improvement with design and support colleagues; implement and review changes; "
            "investigate feedback; and share what you learned in a short team walkthrough.\n\n"
            f"What you bring\nPractical experience with {skills}. We value thoughtful trade-offs, readable work and respectful collaboration. "
            "Equivalent project and community experience is welcome.\n\n"
            "Working together\nThis original scenario includes a learning budget, flexible start times and accessible interviews solely to exercise the interface. "
            "There is no application process, external destination, account action or real offer."
        )
        rows.append({
            "job_id": number, "posting_id": number, "title": title, "employer_name": f"{studio} (fictional)",
            "content_kind": "full", "seniority": level, "source_seniority_text": level.replace("_", " ").capitalize(),
            "description_text": description, "description_excerpt": description.split("\n\n")[1][:260],
            "locations": locations, "compensation": compensation,
            "work_authorization_text": "Fictional Canada-based scenario; not an eligibility requirement for a real job.",
            "sponsorship_text": "Not applicable: fictional visual fixture.",
            "source_published_at": now - timedelta(days=number % 12), "source_updated_at": None,
            "first_observed_at": now - timedelta(days=number % 12), "last_observed_at": now,
            "application_url": "", "application_link_kind": "", "source_url": "",
            "source_name": "Original fictional visual fixtures",
            "attribution_text": "Original fictional content for local visual testing only. Not a real vacancy or source approval.",
        })
    return rows

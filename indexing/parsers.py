"""Documented contracts, not permission grants.

Greenhouse: docs.greenhouse.io/job-board.html GET /v1/boards/{token}/jobs?content=true.
Lever: github.com/lever/postings-api GET /v0/postings/{site}?mode=json.
JSON-LD: schema.org/JobPosting, exact approved employer page only (no link crawling).
Jobicy: jobicy.com/jobs-rss-feed GET /api/jobs, public Jobicy listing links only.
This bounded latest-page adapter is always partial, not a complete feed traversal.
Only exact Canada/Anywhere/Worldwide eligibility labels are normalized; salary
periods are exact explicit units, and salary location association stays unknown.
The canonical schema has no expiry field: expiryDate can mark a listing closed;
missing expiry stays unknown while the active feed establishes open source_state.
Feed absence never means closed.
licensed_json: project canonical schema_version=1/coverage/records envelope, supplied by
an explicitly licensed feed owner. Every adapter requires an approved manifest.
No Workday CXS, Ashby public aggregator, or guessed partner/API contracts are supported.
Descriptions are plain text, geography is preserved rather than inferred from prose.
The JSON-LD contract accepts root/list/@graph JobPosting objects with scalar/value
identifiers, exact hiringOrganization.name, description, title, url and structured
jobLocation.address fields. Present dates must be timezone-aware ISO date-times;
missing validThrough stays unknown, never implicitly open. Other schema.org forms
fail validation rather than being guessed. Greenhouse location labels remain
country-unknown; Lever country is used only for a single explicitly listed office.
Lever salaryRange amounts/currency are explicit with unknown location association;
the unenumerated interval is retained verbatim, not guessed into a salary period.
Other provider optional compensation variants are not normalized; licensed_json
supports the complete canonical explicit/predicted compensation schema.
No pagination, related URLs, detail links, or discovered pages are followed.
"""
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from decimal import Decimal
from urllib.parse import urljoin, urldefrag, urlsplit, unquote
from postings.publication import _safe_url
from postings.validation import FixtureError, MAX_BYTES, _pairs, _constant, _depth, parse_envelope, require, timestamp


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        if tag in ('p', 'br', 'li', 'div') and not self.hidden:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(value):
    require(isinstance(value, str), 'description_type')
    parser = PlainText()
    parser.feed(value)
    return ''.join(parser.parts).strip()


def load(payload):
    try:
        data = json.loads(payload.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_float=Decimal, parse_constant=_constant)
        _depth(data)
        return data
    except (ValueError, UnicodeError, RecursionError):
        raise FixtureError('provider_json') from None


def base(identifier, title, description, application, source, config):
    require(type(identifier) in (str, int), 'provider_identity')
    return dict(record_kind='complete', external_id=str(identifier), title=title,
                employer_name=config['employer_name'], description_text=description,
                content_kind='full_description', application_url=application,
                application_link_kind='employer', source_url=source,
                source_state='open', locations=[], compensation=[])


def location(label, *, country=None, work_model='unknown', index=0, city=None, region=None):
    return dict(location_key=str(index), original_text=label, country_code=country,
                city=city, region=region, work_model=work_model, evidence={})


class JsonLDPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.active = False
        self.blocks = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script' and dict(attrs).get('type', '').lower() == 'application/ld+json':
            self.active = True
            self.blocks.append('')

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.blocks[-1] += data



class CandidateLinks(HTMLParser):
    """Extract anchors only; scripts, base URLs and linked documents are never followed."""
    def __init__(self, endpoint, allowed_hosts, limit):
        super().__init__(convert_charrefs=True)
        self.endpoint, self.allowed_hosts, self.limit = endpoint, allowed_hosts, limit
        self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag != 'a':
            return
        href = dict(attrs).get('href')
        if not isinstance(href, str) or not href:
            return
        try:
            value = urldefrag(urljoin(self.endpoint, href))[0]
        except ValueError:
            return
        if value != self.endpoint and _safe_url(value, self.allowed_hosts):
            self.links.add(value)
            require(len(self.links) <= self.limit, 'discovery_limit')


def parse_candidates(payload, *, endpoint, allowed_hosts, max_records):
    parser = CandidateLinks(endpoint, allowed_hosts, max_records)
    try:
        parser.feed(payload.decode('utf-8'))
        parser.close()
    except UnicodeError:
        raise FixtureError('page_encoding') from None
    return sorted(parser.links)

def parse(adapter, payload, config, *, max_records=100, endpoint=''):
    if adapter == 'licensed_json':
        result = parse_envelope(payload)
        require(len(result['records']) <= max_records, 'record_limit')
        return result
    records = []
    if adapter == 'greenhouse':
        data = load(payload)
        require(isinstance(data, dict) and isinstance(data.get('jobs'), list), 'greenhouse_schema')
        rows = data['jobs']
        require(len(rows) <= max_records, 'record_limit')
        meta = data.get('meta', {})
        require(isinstance(meta, dict) and type(meta.get('total', len(rows))) is int
                and meta.get('total', len(rows)) == len(rows), 'incomplete_snapshot')
        for row in rows:
            require(isinstance(row, dict), 'greenhouse_schema')
            item = base(row.get('id'), row.get('title'), plain(row.get('content')), row.get('absolute_url'), row.get('absolute_url'), config)
            item['source_updated_at'] = row.get('updated_at')
            place = row.get('location', {})
            require(isinstance(place, dict), 'greenhouse_location')
            label = place.get('name')
            if label:
                item['locations'] = [location(label)]
            records.append(item)
    elif adapter == 'lever':
        rows = load(payload)
        require(isinstance(rows, list) and len(rows) <= max_records, 'lever_schema')
        # Exact approved endpoint deliberately uses no skip/limit. No pagination expansion.
        for row in rows:
            require(isinstance(row, dict), 'lever_schema')
            description = row.get('descriptionPlain')
            require(isinstance(description, str), 'lever_description')
            sections = row.get('lists', [])
            require(isinstance(sections, list), 'lever_sections')
            for section in sections:
                require(isinstance(section, dict) and isinstance(section.get('text', ''), str), 'lever_sections')
                description += '\n' + section.get('text', '') + '\n' + plain(section.get('content', ''))
            additional = row.get('additionalPlain') or ''
            require(isinstance(additional, str), 'lever_description')
            description += '\n' + additional
            item = base(row.get('id'), row.get('text'), description, row.get('applyUrl'), row.get('hostedUrl'), config)
            categories = row.get('categories', {})
            require(isinstance(categories, dict), 'lever_categories')
            labels = categories.get('allLocations') or ([categories['location']] if categories.get('location') else [])
            require(isinstance(labels, list) and len(labels) <= 20, 'location_limit')
            model = row.get('workplaceType', 'unknown')
            if model == 'on-site':
                model = 'onsite'
            if model not in ('remote', 'hybrid', 'onsite'):
                model = 'unknown'
            item['locations'] = [location(label, country=row.get('country') if len(labels) == 1 else None,
                                          work_model=model if len(labels) == 1 or label == categories.get('location') else 'unknown',
                                          index=i) for i, label in enumerate(labels)]
            salary = row.get('salaryRange')
            if salary is not None:
                require(isinstance(salary, dict), 'lever_salary')
                item['compensation'] = [{'location_key': None, 'scope_kind': 'unknown',
                    'scope_text': salary.get('interval'), 'lower_amount': salary.get('min'),
                    'upper_amount': salary.get('max'), 'currency': salary.get('currency'),
                    'period': None, 'basis': 'explicit', 'evidence': {'field': 'salaryRange'}}]
            records.append(item)
    elif adapter == 'jobicy':
        require(isinstance(payload, bytes) and len(payload) <= MAX_BYTES, 'input_size')
        data = load(payload)
        require(isinstance(data, dict) and data.get('success') is True
                and type(data.get('statusCode')) is int and data['statusCode'] == 200,
                'jobicy_success')
        rows = data.get('jobs')
        require(isinstance(rows, list), 'jobicy_schema')
        require(len(rows) <= min(max_records, 100), 'record_limit')
        require(type(data.get('jobCount')) is int and data['jobCount'] == len(rows),
                'jobicy_count')
        require(type(data.get('hasMore')) is bool and 'nextCursor' in data,
                'jobicy_pagination')
        cursor = data['nextCursor']
        require(cursor is None or isinstance(cursor, str) and bool(cursor.strip()),
                'jobicy_pagination')
        require(data['hasMore'] == (cursor is not None), 'jobicy_pagination')
        periods = {'hour': 'hour', 'hourly': 'hour', 'day': 'day', 'daily': 'day',
                   'week': 'week', 'weekly': 'week', 'month': 'month', 'monthly': 'month',
                   'year': 'year', 'yearly': 'year'}
        for row in rows:
            require(isinstance(row, dict) and type(row.get('id')) is int
                    and row['id'] > 0, 'jobicy_identity')
            supplied_url = row.get('url')
            require(_safe_url(supplied_url, ['jobicy.com']), 'jobicy_url')
            parts = urlsplit(supplied_url)
            path = unquote(parts.path)
            require(parts.netloc == 'jobicy.com' and '#' not in supplied_url
                    and path.startswith('/jobs/') and bool(path[len('/jobs/'):].strip('/'))
                    and '\\' not in path and not any(segment in ('.', '..') for segment in path.split('/')),
                    'jobicy_url')
            item = base(row['id'], row.get('jobTitle'), plain(row.get('jobDescription')),
                        supplied_url, supplied_url, config)
            item['employer_name'] = row.get('companyName')
            item['application_link_kind'] = 'aggregator'
            item['source_published_at'] = row.get('pubDate')
            item['source_seniority_text'] = row.get('jobLevel')
            expiry = timestamp(row.get('expiryDate'))
            item['source_state'] = ('closed' if expiry is not None and expiry <= datetime.now(timezone.utc)
                                    else 'open')
            label = row.get('jobGeo')
            require(isinstance(label, str) and bool(label.strip()), 'jobicy_location')
            labels = [part.strip() for part in label.split(',')]
            require(all(labels), 'jobicy_location')
            item['locations'] = [location(label, country='CA' if label.strip() == 'Canada' else None,
                                          work_model='remote')]
            item['geography'] = {'eligible_countries': ['CA'] if 'Canada' in labels else None,
                                 'worldwide': True if label.strip() in ('Anywhere', 'Worldwide') else None,
                                 'restriction_text': label}
            if row.get('salaryMin') is not None or row.get('salaryMax') is not None:
                period = row.get('salaryPeriod')
                require(period is None or isinstance(period, str), 'jobicy_salary_period')
                item['compensation'] = [{'location_key': None, 'scope_kind': 'unknown',
                    'scope_text': period, 'lower_amount': row.get('salaryMin'),
                    'upper_amount': row.get('salaryMax'), 'currency': row.get('salaryCurrency'),
                    'period': periods.get(period), 'basis': 'explicit',
                    'evidence': {'fields': ['salaryMin', 'salaryMax', 'salaryCurrency', 'salaryPeriod']}}]
            records.append(item)
    elif adapter == 'jsonld':
        page = JsonLDPage()
        try:
            page.feed(payload.decode('utf-8'))
        except UnicodeError:
            raise FixtureError('page_encoding') from None
        require(len(page.blocks) <= 20, 'jsonld_limit')
        nodes = []
        for block in page.blocks:
            data = load(block.encode('utf-8'))
            if isinstance(data, dict) and '@graph' in data:
                data = data['@graph']
            nodes.extend(data if isinstance(data, list) else [data])
        require(len(nodes) <= 100, 'jsonld_limit')
        for row in nodes:
            if not isinstance(row, dict) or row.get('@type') != 'JobPosting':
                continue
            organization = row.get('hiringOrganization', {})
            require(isinstance(organization, dict) and organization.get('name') == config['employer_name'], 'employer_scope')
            identifier = row.get('identifier')
            if isinstance(identifier, dict):
                identifier = identifier.get('value')
            item = base(identifier, row.get('title'), plain(row.get('description')), row.get('url'), endpoint, config)
            item['source_published_at'] = row.get('datePosted')
            item['source_state'] = 'unknown'
            valid = row.get('validThrough')
            if valid:
                item['source_state'] = 'open' if timestamp(valid) > datetime.now(timezone.utc) else 'closed'
            places = row.get('jobLocation', [])
            places = places if isinstance(places, list) else [places]
            require(len(places) <= 20, 'location_limit')
            for i, place in enumerate(places):
                require(isinstance(place, dict), 'jsonld_location')
                address = place.get('address', {})
                require(isinstance(address, dict), 'jsonld_location')
                country = address.get('addressCountry')
                if isinstance(country, dict):
                    country = country.get('name')
                label = ', '.join(str(address[k]) for k in ('addressLocality', 'addressRegion', 'addressCountry') if isinstance(address.get(k), str))
                item['locations'].append(location(label or 'Unspecified', country=country, city=address.get('addressLocality'), region=address.get('addressRegion'), index=i))
            records.append(item)
        require(bool(records), 'no_jobposting')
    else:
        raise FixtureError('unsupported_adapter')
    require(len(records) <= max_records, 'record_limit')
    # Completeness is a separately reviewed manifest assertion, never inferred from success.
    return {'schema_version': 1, 'coverage': 'complete' if adapter != 'jobicy' and config.get('authoritative_snapshot') is True else 'partial', 'records': records}

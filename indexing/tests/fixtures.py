"""Entirely invented source payloads; no employer or live posting data."""
import json

EMPLOYER = 'Invented Polar Circuit'
CONFIG = {'employer_name': EMPLOYER, 'method_reference': 'original-test-contract',
          'rights_reference': 'invented-test-grant', 'authoritative_snapshot': True}
RECORD = {'record_kind':'complete','external_id':'invented-001','employer_name':EMPLOYER,
          'title':'Software Developer','description_text':'Build imaginary observatories.',
          'content_kind':'full_description','application_url':'https://careers.example.invalid/apply/1',
          'application_link_kind':'employer','source_url':'https://careers.example.invalid/jobs/1',
          'source_state':'open','locations':[{'location_key':'0','original_text':'Ottawa, Canada',
          'country_code':'CA','city':'Ottawa','region':'Ontario','work_model':'onsite','evidence':{}}]}
GREENHOUSE = {'jobs':[{'id':123,'title':RECORD['title'],'content':'<p>Build <b>imaginary</b> observatories.</p>',
              'absolute_url':RECORD['source_url'],'updated_at':'2026-12-01T00:00:00Z',
              'location':{'name':'Ottawa, Canada'}}],'meta':{'total':1}}
LEVER = [{'id':'invented-lever-1','text':RECORD['title'],'descriptionPlain':RECORD['description_text'],
          'lists':[{'text':'Imaginary responsibilities','content':'<ul><li>Invent maps</li></ul>'}],
          'additionalPlain':'No real opening.','applyUrl':RECORD['application_url'],
          'hostedUrl':RECORD['source_url'],'categories':{'location':'Ottawa, Canada','allLocations':['Ottawa, Canada']},
          'country':'CA','workplaceType':'hybrid'}]
JSONLD = {'@context':'https://schema.org','@type':'JobPosting','identifier':{'value':'invented-jsonld-1'},
          'hiringOrganization':{'name':EMPLOYER},'title':RECORD['title'],'description':'<p>Imaginary work.</p>',
          'url':RECORD['application_url'],'datePosted':'2026-12-01T00:00:00Z','validThrough':'2099-12-31T00:00:00Z',
          'jobLocation':{'@type':'Place','address':{'addressLocality':'Ottawa','addressRegion':'Ontario','addressCountry':'CA'}}}


def payload(rows=None, coverage='complete'):
    return json.dumps({'schema_version':1,'coverage':coverage,'records':[RECORD] if rows is None else rows}).encode()

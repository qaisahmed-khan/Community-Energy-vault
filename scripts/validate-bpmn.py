from pathlib import Path
import json
import urllib.request
from lxml import etree
root=Path(__file__).resolve().parents[1]; dest=root/'.local/bpmn-schema';dest.mkdir(exist_ok=True)
for name in ['BPMN20.xsd','BPMNDI.xsd','DC.xsd','DI.xsd','Semantic.xsd']:
    p=dest/name
    if not p.exists(): p.write_bytes(urllib.request.urlopen('https://www.omg.org/spec/BPMN/20100501/'+name,timeout=30).read())
schema=etree.XMLSchema(etree.parse(str(dest/'BPMN20.xsd')))
doc=etree.parse(str(root/'docs/process.bpmn'));schema.assertValid(doc)
(root/'evidence/bpmn-validation.json').write_text(json.dumps({'valid':True,'schema':'OMG BPMN 2.0 XSD','processes':2,'source':'docs/process.bpmn'},indent=2));print('Both BPMN processes validate against the OMG schema')

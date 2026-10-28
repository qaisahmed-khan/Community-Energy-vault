"""Editable BPMN/source diagrams plus matching SVG and PDF figures."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor,white
from reportlab.lib.pagesizes import A4,landscape

root=Path(__file__).resolve().parents[1]; docs=root/'docs'; docs.mkdir(exist_ok=True)
ns='http://www.omg.org/spec/BPMN/20100524/MODEL'; di='http://www.omg.org/spec/BPMN/20100524/DI'; dc='http://www.omg.org/spec/DD/20100524/DC'; ddi='http://www.omg.org/spec/DD/20100524/DI'
for prefix,uri in [('bpmn',ns),('bpmndi',di),('dc',dc),('di',ddi)]: ET.register_namespace(prefix,uri)
def tag(n): return '{'+ns+'}'+n
definitions=ET.Element(tag('definitions'),{'id':'CEVDefinitions','targetNamespace':'https://cev.example/prototype'})
models=[('centralized','Centralized comparison (as-is)',[
('startEvent','Start','Manager'),('task','Read meters','Manager'),('exclusiveGateway','Valid?','Manager'),('task','Calculate invoices','Manager'),('task','Collect receipts','Manager'),('task','Calculate shares','Manager'),('task','Authorize payouts','Manager'),('endEvent','Finish','Manager')]),
('implemented','Implemented contract process (to-be)',[
('startEvent','Start','Oracle'),('task','Simulate / validate','Oracle'),('exclusiveGateway','Valid?','Oracle'),('task','Settle ten readings','Contract'),('task','Confirm receipts','Payment recorder'),('exclusiveGateway','12 months?','Keeper'),('task','Reserve annual pool','Keeper'),('task','Confirm / retry payouts','Payment recorder'),('task','Close / open year','Keeper'),('endEvent','Finish','Keeper')])]

def positions(count):
    return [(40+(i%5)*150,110+(i//5)*180) for i in range(count)]

svg=[]
for model,title,nodes in models:
    process=ET.SubElement(definitions,tag('process'),{'id':model,'name':title,'isExecutable':'false'})
    laneSet=ET.SubElement(process,tag('laneSet'),{'id':model+'_lanes'})
    lane_nodes={}
    for i,(kind,label,role) in enumerate(nodes): lane_nodes.setdefault(role,[]).append(f'{model}_n{i}')
    for j,(role,refs) in enumerate(lane_nodes.items()):
        lane=ET.SubElement(laneSet,tag('lane'),{'id':f'{model}_lane{j}','name':role})
        for ref in refs: ET.SubElement(lane,tag('flowNodeRef')).text=ref
    flows=[(i,i+1,'Yes' if i==2 else '') for i in range(len(nodes)-1)]+[(2,1,'No: repair')]
    if model=='implemented': flows += [(5,1,'No: next month')]
    for i,(kind,label,role) in enumerate(nodes):
        e=ET.SubElement(process,tag(kind),{'id':f'{model}_n{i}','name':label})
        for j,(src,dst,_) in enumerate(flows):
            if dst==i: ET.SubElement(e,tag('incoming')).text=f'{model}_f{j}'
        for j,(src,dst,_) in enumerate(flows):
            if src==i: ET.SubElement(e,tag('outgoing')).text=f'{model}_f{j}'
    for j,(src,dst,label) in enumerate(flows): ET.SubElement(process,tag('sequenceFlow'),{'id':f'{model}_f{j}','sourceRef':f'{model}_n{src}','targetRef':f'{model}_n{dst}','name':label})
    plane=ET.SubElement(ET.SubElement(definitions,'{'+di+'}BPMNDiagram',{'id':model+'_diagram'}),'{'+di+'}BPMNPlane',{'id':model+'_plane','bpmnElement':model})
    coords=positions(len(nodes))
    for i,(x,y) in enumerate(coords):
        shape=ET.SubElement(plane,'{'+di+'}BPMNShape',{'id':f'{model}_shape{i}','bpmnElement':f'{model}_n{i}'})
        ET.SubElement(shape,'{'+dc+'}Bounds',{'x':str(x),'y':str(y),'width':'125','height':'75'})
    for j,(src,dst,_) in enumerate(flows):
        edge=ET.SubElement(plane,'{'+di+'}BPMNEdge',{'id':f'{model}_edge{j}','bpmnElement':f'{model}_f{j}'})
        for x,y in [(coords[src][0]+125,coords[src][1]+37),(coords[dst][0],coords[dst][1]+37)]: ET.SubElement(edge,'{'+ddi+'}waypoint',{'x':str(x),'y':str(y)})
for diagram_node in list(definitions.findall('{'+di+'}BPMNDiagram')):
    definitions.remove(diagram_node); definitions.append(diagram_node)
ET.ElementTree(definitions).write(docs/'process.bpmn',encoding='utf-8',xml_declaration=True)

def diagram(title,subtitle,items,file):
    w,h=landscape(A4); c=canvas.Canvas(str(docs/f'{file}.pdf'),pagesize=(w,h))
    c.setFillColor(HexColor('#f3f9fa'));c.rect(0,0,w,h,fill=1,stroke=0)
    c.setFillColor(HexColor('#075c68'));c.setFont('Helvetica-Bold',20);c.drawString(28,h-42,title)
    c.setFont('Helvetica',10);c.drawString(28,h-62,subtitle)
    pieces=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="#f3f9fa"/><text x="28" y="42" font-family="Arial" font-size="20" fill="#075c68">{escape(title)}</text><text x="28" y="62" font-family="Arial" font-size="10">{escape(subtitle)}</text>']
    for i,(label,detail) in enumerate(items):
        y=h-95-i*78
        c.setFillColor(white);c.setStrokeColor(HexColor('#008c91'));c.roundRect(28,y-58,w-56,62,8,fill=1,stroke=1)
        c.setFillColor(HexColor('#075c68'));c.setFont('Helvetica-Bold',12);c.drawString(42,y-16,label)
        c.setFont('Helvetica',10);c.drawString(42,y-37,detail)
        sy=h-y-4
        pieces.append(f'<rect x="28" y="{sy}" width="{w-56}" height="62" rx="8" fill="white" stroke="#008c91"/><text x="42" y="{sy+20}" font-family="Arial" font-size="12" fill="#075c68">{escape(label)}</text><text x="42" y="{sy+41}" font-family="Arial" font-size="10">{escape(detail)}</text>')
        if i<len(items)-1:
            c.line(w/2,y-58,w/2,y-74); pieces.append(f'<path d="M {w/2} {h-y+58} v 16" stroke="#008c91"/>')
    c.setFont('Helvetica',9);c.drawString(28,22,'Community Energy Vault | simulated inputs and euro accounting | implementation figures')
    c.save();pieces.append('</svg>');(docs/f'{file}.svg').write_text(''.join(pieces))

diagram('Five-layer architecture','The contract is authoritative; private projections are rebuildable.',[
('1. Client','Streamlit: overview, energy, household, payments, annual close, governance, audit.'),
('2. Application / API','Python service + web3.py + Solidity; oracle inputs, conditional release, salted commitments.'),
('3. Consensus','Hardhat development mining locally; Ethereum Sepolia consensus for public deployment.'),
('4. Ledger','Contract storage + events: invoices, signed credits, euro vault, reservations, ballots.'),
('5. Nodes & network','Local JSON-RPC 31337; Sepolia HTTPS RPC 11155111. Households are clients.')],'architecture')
(docs/'architecture.mmd').write_text('flowchart TD\n A[1 Client: Streamlit] --> B[2 Application: Python service + Solidity]\n B --> C[3 Consensus: local mining / Sepolia]\n C --> D[4 Ledger: contract storage + events]\n D --> E[5 Nodes and network: JSON-RPC]\n B --- F[Private SQLite + raw meter traces]\n')
diagram('Community accounting processes','BPMN source: process.bpmn (start/end, lanes, tasks, gateways, sequence flows).',[
('Centralized comparison: as-is','Manager reads meters -> validates (repair invalid input) -> computes invoices.'),
('Centralized close','Manager records receipts -> calculates shares -> authorizes payouts; trust is concentrated.'),
('Implemented monthly route','Oracle validates -> contract settles ten -> recorder confirms receipts -> repeat 12 months.'),
('Implemented annual route','Keeper reserves weights and shares -> recorder confirms payouts -> keeper closes year.'),
('Governance alongside accounting','Member proposes -> ten ballots -> 120 seconds -> 8 yes approves -> activate when due.')],'process')
diagram('Community Energy Vault: demonstration','Local EVM prototype. Public-testnet completion requires confirmed Sepolia evidence.',[
('1. Monthly G1','H07 uses 145 kWh: -45 kWh credit, EUR 9.00 invoice; EUR 4.00 receipt leaves EUR 5.00.'),
('2. Annual G2','Twelve vectors collect EUR 72.00; reserve EUR 48.00 to H01 and EUR 24.00 to H02.'),
('3. Release and close','Failed payout leaves reservation; confirm both -> EUR 0.00 vault -> open 2028.'),
('4. Governance and correction','Seven yes rejects; eight yes approves after deadline. Correct only unpaid current-year use.'),
('5. Audit and trust boundary','Review chain events and reconciliation. Meters, payments and demo key custody are trusted.')],'business-process')
print('Created 3 PDF/SVG figures, BPMN XML and editable architecture source')

# Render actual BPMN symbols for both models, preserving the editable XML.
w,h=landscape(A4); c=canvas.Canvas(str(docs/'process.pdf'),pagesize=(w,h)); pieces=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{2*h}">']
for page,(model,title,nodes) in enumerate(models):
    offset=page*h
    c.setFillColor(HexColor('#f3f9fa'));c.rect(0,0,w,h,fill=1,stroke=0);c.setFillColor(HexColor('#075c68'));c.setFont('Helvetica-Bold',20);c.drawString(28,h-42,title)
    c.setFont('Helvetica',10);c.drawString(28,h-65,'BPMN 2.0 | role labels identify lanes in the editable XML source')
    pieces.append(f'<g transform="translate(0,{offset})"><rect width="{w}" height="{h}" fill="#f3f9fa"/><text x="28" y="42" font-family="Arial" font-size="20" fill="#075c68">{escape(title)}</text>')
    coords=[(37+(i%5)*158,140+(i//5)*190) for i in range(len(nodes))]
    flows=[(i,i+1,'Yes' if i==2 or (model=='implemented' and i==5) else '') for i in range(len(nodes)-1)]+[(2,1,'Repair invalid input')]
    if model=='implemented': flows.append((5,1,'Next month'))
    for j,(src,dst,label) in enumerate(flows):
        x,y=coords[src];xx,yy=coords[dst]
        if dst==src+1 and src%5<4: pts=[(x+(87 if nodes[src][0]=='startEvent' else 124),y+36),(xx+(37 if nodes[dst][0]=='endEvent' else 0),y+36)]
        elif dst==src+1: pts=[(x+124,y+36),(x+137,y+36),(x+137,y+118),(xx-13,y+118),(xx-13,yy+36),(xx,yy+36)]
        elif src==2: pts=[(x+62,y+72),(x+62,y+104),(xx+25,y+104),(xx+25,yy+72)]
        else: pts=[(x+62,y),(x+62,y-36),(xx+99,y-36),(xx+99,yy+72)]
        c.setStrokeColor(HexColor('#598087'));c.setLineWidth(1)
        path=c.beginPath();path.moveTo(pts[0][0],h-pts[0][1]);
        for a,b in pts[1:]:path.lineTo(a,h-b)
        c.drawPath(path)
        a,b=pts[-1];u,v=pts[-2];
        if a!=u: arrow=[(a,b),(a-5 if a>u else a+5,b-3),(a-5 if a>u else a+5,b+3)]
        else: arrow=[(a,b),(a-3,b-5 if b>v else b+5),(a+3,b-5 if b>v else b+5)]
        path=c.beginPath();path.moveTo(arrow[0][0],h-arrow[0][1]);
        for aa,bb in arrow[1:]:path.lineTo(aa,h-bb)
        path.close();c.setFillColor(HexColor('#598087'));c.drawPath(path,fill=1)
        pieces.append('<polyline points="'+' '.join(f'{a},{b}' for a,b in pts)+'" fill="none" stroke="#598087"/><polygon points="'+' '.join(f'{a},{b}' for a,b in arrow)+'" fill="#598087"/>')
        if label:
            lx,ly=pts[len(pts)//2];c.setFont('Helvetica',8);c.drawString(lx+2,h-ly-11,label);pieces.append(f'<text x="{lx+2}" y="{ly+11}" font-family="Arial" font-size="8">{escape(label)}</text>')
    for i,(kind,label,role) in enumerate(nodes):
        x,y=coords[i];c.setStrokeColor(HexColor('#008c91'));c.setFillColor(white);c.setLineWidth(1.5)
        if kind in ('startEvent','endEvent'):
            c.circle(x+62,h-y-36,25,fill=1);pieces.append(f'<circle cx="{x+62}" cy="{y+36}" r="25" fill="white" stroke="#008c91" stroke-width="2"/>')
            if kind=='endEvent':c.circle(x+62,h-y-36,21);pieces.append(f'<circle cx="{x+62}" cy="{y+36}" r="21" fill="none" stroke="#008c91"/>')
        elif kind=='exclusiveGateway':
            pts=[(x+62,y),(x+124,y+36),(x+62,y+72),(x,y+36)];path=c.beginPath();path.moveTo(pts[0][0],h-pts[0][1]);
            for a,b in pts[1:]:path.lineTo(a,h-b)
            path.close();c.drawPath(path,fill=1);pieces.append('<polygon points="'+' '.join(f'{a},{b}' for a,b in pts)+'" fill="white" stroke="#008c91"/>')
        else:c.roundRect(x,h-y-72,124,72,7,fill=1);pieces.append(f'<rect x="{x}" y="{y}" width="124" height="72" rx="7" fill="white" stroke="#008c91"/>')
        c.setFillColor(HexColor('#075c68'));c.setFont('Helvetica',9);c.drawCentredString(x+62,h-y-39,label)
        c.setFont('Helvetica',8);c.drawCentredString(x+62,h-y-88,role)
        pieces.append(f'<text x="{x+62}" y="{y+39}" text-anchor="middle" font-family="Arial" font-size="9" fill="#075c68">{escape(label)}</text><text x="{x+62}" y="{y+88}" text-anchor="middle" font-family="Arial" font-size="8">{escape(role)}</text>')
    c.setFont('Helvetica',10);c.drawString(28,65,'Governance: propose -> ten identity ballots -> deadline -> >=8 yes -> due-period activation.' if model=='implemented' else 'Comparison only: a central manager controls calculation, recording and authorization.')
    c.setFont('Helvetica',9);c.drawString(28,40,'Synthetic meter inputs and simulated euro confirmations; no bank or physical transfer is proven.')
    c.showPage();pieces.append('</g>')
c.save();pieces.append('</svg>');(docs/'process.svg').write_text(''.join(pieces))

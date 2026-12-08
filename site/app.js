'use strict';

// Every record comes from the catalog's CSV files, which the build copies into data/.
// One colour per category of the APQC Process Classification Framework, by hierarchy ID. Shapes repeat.
const CATEGORY_STYLES = {
  '1.0': {color:'#208f9e',species:'Manta ray',shape:'manta',short:'Strategy'},
  '2.0': {color:'#3e7ec8',species:'Clownfish',shape:'clownfish',short:'Products'},
  '3.0': {color:'#d07a3c',species:'Pufferfish',shape:'puffer',short:'Marketing and sales'},
  '4.0': {color:'#579362',species:'Crab',shape:'crab',short:'Supply chain'},
  '5.0': {color:'#9a6b4f',species:'Dolphin',shape:'dolphin',short:'Service delivery'},
  '6.0': {color:'#c05a88',species:'Jellyfish',shape:'jelly',short:'Customer service'},
  '7.0': {color:'#a3a13c',species:'Nautilus',shape:'nautilus',short:'Human capital'},
  '8.0': {color:'#8064d2',species:'Octopus',shape:'octopus',short:'IT'},
  '9.0': {color:'#bb8c27',species:'Nautilus',shape:'nautilus',short:'Finance'},
  '10.0': {color:'#6f7fa8',species:'Crab',shape:'crab',short:'Assets'},
  '11.0': {color:'#c44f4f',species:'Pufferfish',shape:'puffer',short:'Risk and compliance'},
  '12.0': {color:'#4bb0a0',species:'Manta ray',shape:'manta',short:'External relations'},
  '13.0': {color:'#b06fc4',species:'Clownfish',shape:'clownfish',short:'Business capabilities'}
};
const NO_CATEGORY = {color:'#7f8ea3',species:'Minnow',shape:'minnow',short:'No process'};
const NONE = 'none';
const SHAPES = {
  octopus:'M46 58C42 38 51 17 78 16C104 15 115 36 112 58C106 74 50 74 46 58ZM54 67C52 80 32 82 31 94M65 69C63 84 50 87 49 100M77 70V101M89 69C95 85 106 86 107 99M101 66C108 79 126 80 130 94M58 46H98V61H58Z',
  manta:'M80 27C62 50 35 61 10 48C28 80 58 72 80 81C102 72 131 80 151 48C126 61 99 50 80 27ZM70 38L68 21M91 38L93 21M80 81C74 93 82 99 92 105M66 49H95V61H66Z',
  dolphin:'M14 62C34 42 53 39 63 38C75 20 86 18 99 21L84 38C103 35 121 41 133 51L151 35L147 55L151 75L131 62C111 75 89 79 62 75C43 76 28 70 24 65L10 65M68 74C69 86 78 92 88 95M37 48H65V62H37Z',
  nautilus:'M61 54C61 33 75 18 96 18C117 18 132 34 132 55C132 76 117 91 96 91C75 91 61 76 61 54ZM96 54C86 41 74 50 76 62C78 79 104 80 114 64C126 44 107 27 90 31C75 34 70 46 71 55M62 55C43 48 40 79 63 79M47 60H61M46 68H61M45 56L22 48M43 64L16 63M47 73L24 84',
  clownfish:'M23 55C23 17 130 17 130 55C130 92 23 92 23 55ZM124 50L151 32L146 56L151 80L125 65M60 29L56 81M86 27L86 83M109 34L112 77M28 46H52V63H28ZM59 29C69 15 84 20 96 28M62 79C75 96 88 87 95 80',
  crab:'M38 54C38 23 123 23 123 54C123 85 38 85 38 54ZM42 47L24 37L19 22M119 47L137 35L143 21M49 69L39 85L25 96M66 74L60 94L56 103M81 77V105M96 73L104 92L111 103M111 68L124 84L138 95M17 27L7 18L13 10L19 19L27 10L31 19L23 29M141 27L132 18L137 10L144 19L151 10L157 19L148 30M55 33L54 19M88 31L91 17M50 46H86V64H50Z',
  puffer:'M50 55C50 30 110 30 110 55C110 80 50 80 50 55ZM110 55L130 40L126 55L130 70ZM80 30V18M64 34L58 24M96 34L102 24M80 80V92M64 76L58 86M96 76L102 86M52 44L42 36M52 66L42 74M58 47H90V62H58Z',
  jelly:'M40 58C40 22 120 22 120 58C110 64 50 64 40 58ZM52 62C48 76 58 86 52 102M68 63C70 80 62 90 68 106M84 63C82 80 90 90 84 106M100 62C104 76 94 86 100 102M62 42H98V56H62Z',
  minnow:'M30 55C50 32 104 32 124 55C104 78 50 78 30 55ZM124 55L146 40V70ZM70 34L80 22L92 34M60 46H92V62H60Z'
};
const AGENT_COLUMNS = ['agent_id','name','url','description','publisher','source_url','first_seen','created_on','stars','primary','license','pricing_model'];
const PUBLISHERS = [['Organization','#4779be'],['Personal account','#8b67cc'],['Product website','#239ba4'],['Marketplace listing','#c9874a']];
const HABITAT_SIZE = 36;
let CATEGORIES = [];
let COVERAGE = [];
let DATA = [];
let STATEMENTS = 0;
let LABELS = 0;
let ACTIVITY_TITLES = new Map();
let ONET_TASKS = new Map();
let INDUSTRIES = new Map();
let OCCUPATIONS = [];
let OCCUPATION_TITLES = new Map();
// O*NET's Job Zone titles: how much preparation the work of an occupation needs.
const JOB_ZONES = {1:'little or no preparation',2:'some preparation',3:'medium preparation',4:'considerable preparation',5:'extensive preparation'};
const PUBLISHER_BASES = {
  github_organization_account:'a GitHub organization account',github_user_account:'a GitHub user account',
  web_page_only:'a product website only',no_evidence:'no passage on its own pages',
  seller_profile_text:'its AWS Marketplace seller profile',github_profile_text:'its GitHub profile',license_copyright:'the copyright line of its LICENSE'
};
let USAGE = [];
const $ = s=>document.querySelector(s);
const $$ = s=>Array.from(document.querySelectorAll(s));
const esc = value=>String(value).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const pad = n=>String(n).padStart(2,'0');
const agentCount = n=>`${n} agent${n===1?'':'s'}`;

const styleFor = id=>CATEGORY_STYLES[id]||NO_CATEGORY;
const categoryName = id=>id===NONE?'No process label':(CATEGORIES.find(c=>c.hierarchy_id===id)?.name||id);
const shortName = id=>styleFor(id).short;
function fishSVG(id){
  const s=styleFor(id);
  return `<svg viewBox="0 0 160 110" fill="none" style="color:${s.color}" aria-hidden="true"><path d="${SHAPES[s.shape]}" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/><path d="M65 53h6m7 0h6" stroke="currentColor" stroke-width="2.5"/><circle cx="131" cy="91" r="2" fill="currentColor" opacity=".45"/></svg>`;
}

/** RFC 4180 CSV text -> row objects keyed by the header. */
function parseCsv(text,path){
  const rows=[];let row=[],field='',quoted=false;
  for(let i=0;i<text.length;i++){
    const c=text[i];
    if(quoted){if(c!=='"')field+=c;else if(text[i+1]==='"'){field+='"';i++;}else quoted=false;}
    else if(c==='"')quoted=true;
    else if(c===','){row.push(field);field='';}
    else if(c==='\n'){row.push(field);rows.push(row);row=[];field='';}
    else if(c!=='\r')field+=c;
  }
  if(field||row.length){row.push(field);rows.push(row);}
  if(!rows.length)throw new Error(`${path} is empty`);
  const [header,...body]=rows;
  return body.map(r=>Object.fromEntries(header.map((h,i)=>[h,r[i]??''])));
}
const fetchTable = async path=>parseCsv(await (await fetchOk(path)).text(),path);
const groupBy=(rows,key)=>{const map=new Map();for(const row of rows){if(!map.has(row[key]))map.set(row[key],[]);map.get(row[key]).push(row);}return map;};
async function fetchOk(path){
  const response=await fetch(path,{cache:'no-cache'});
  if(!response.ok)throw new Error(`${path}: HTTP ${response.status}`);
  return response;
}
async function loadCatalog(){
  const names=['agents','listings','github_repos','aws_listings','publishers','processes','attributes','agent_tasks','agent_processes','agent_attributes','agent_activities','agent_occupations','agent_packages','agent_metrics','occupation_coverage','agent_occupation_labels','agent_industries','process_coverage','task_usage','activity_usage'];
  const [tables,dwaText,occupationText,release]=await Promise.all([
    Promise.all(names.map(t=>fetchTable(`data/${t}.csv`))),
    fetchOk('data/onet_dwa_reference.txt').then(r=>r.text()),
    fetchOk('data/onet_occupation_data.txt').then(r=>r.text()),
    fetchOk('data/release.json').then(r=>r.json())
  ]);
  const t=Object.fromEntries(names.map((name,i)=>[name,tables[i]]));
  CATEGORIES=t.processes.filter(p=>p.level==='1');
  COVERAGE=t.process_coverage;
  STATEMENTS=t.agent_tasks.length;
  LABELS=t.agent_processes.length;
  OCCUPATIONS=t.occupation_coverage;
  USAGE=t.activity_usage;
  $('#release-date').textContent=`RELEASE ${release.date}`;
  const tabbed=text=>text.split(/\r?\n/).slice(1).filter(Boolean).map(line=>line.split('\t'));
  // O*NET's tab-separated files. DWA Reference: Element ID, IWA ID, DWA ID, DWA Title. Occupation Data: O*NET-SOC Code, Title, Description.
  ACTIVITY_TITLES=new Map(tabbed(dwaText).map(f=>[f[2],f[3]]));
  OCCUPATION_TITLES=new Map(tabbed(occupationText).map(f=>[f[0],f[1]]));
  const processOf=new Map(t.processes.map(p=>[p.pcf_id,p])),publisherOf=new Map(t.publishers.map(p=>[p.publisher_id,p]));
  const repoOf=new Map(t.github_repos.map(r=>[r.listing_key,r])),awsOf=new Map(t.aws_listings.map(r=>[r.listing_key,r]));
  const of=name=>groupBy(t[name],'agent_id');
  const listingsOf=of('listings'),statementsOf=of('agent_tasks'),labelsOf=of('agent_processes'),attributesOf=of('agent_attributes');
  const activitiesOf=of('agent_activities'),packagesOf=of('agent_packages'),metricsOf=of('agent_metrics'),industriesOf=of('agent_industries');
  const occupationsOf=of('agent_occupations'),occupationLabelOf=new Map(t.agent_occupation_labels.map(l=>[l.agent_id,l]));
  ONET_TASKS=new Map(t.task_usage.map(task=>[task.onet_task_id,task.statement]));
  // Each industry's definition starts "NAICS 2022 sector <code>, <title>:".
  INDUSTRIES=new Map(t.attributes.filter(a=>a.attribute==='industry').map(a=>[a.value,a.definition.match(/^NAICS 2022 sector [\d-]+, ([^:]+):/)?.[1]||words(a.value)]));
  DATA=t.agents.map(agent=>{
    const mine=map=>map.get(agent.agent_id)||[];
    const listings=mine(listingsOf),identity=listings.find(l=>l.match_rule==='identity');
    const repo=listings.map(l=>repoOf.get(l.listing_key)).find(Boolean),aws=listings.map(l=>awsOf.get(l.listing_key)).find(Boolean);
    const publisher=publisherOf.get(agent.publisher_id);
    const kind=identity.channel==='aws'?'Marketplace listing':identity.channel==='web'?'Product website':publisher.type==='organization'?'Organization':'Personal account';
    // The newest month a source reported the metric for.
    const latest=metric=>mine(metricsOf).filter(m=>m.metric===metric).sort((a,b)=>b.month.localeCompare(a.month))[0];
    const labels=mine(labelsOf).map(l=>({...l,process:processOf.get(l.pcf_id)}));
    const categories=labels.filter(l=>l.level==='1').sort((a,b)=>(a.role==='primary'?0:1)-(b.role==='primary'?0:1)||Number(b.confidence)-Number(a.confidence));
    return {...agent,id:agent.agent_id,source_url:identity.url,listings,kind,publisher:publisher.name,publisherRow:publisher,
      occupations:mine(occupationsOf),occupationLabel:occupationLabelOf.get(agent.agent_id),
      created_on:repo?.created_on||'',license:repo?.license||'',pricing_model:aws?.pricing_models||'',
      stars:latest('stars')?.value||'',downloads:latest('downloads_last_month'),
      statements:mine(statementsOf).sort((a,b)=>Number(a.task_no)-Number(b.task_no)),
      categories,groups:labels.filter(l=>l.level==='2'),categoryIds:categories.map(l=>l.process.hierarchy_id),
      primary:categories.find(l=>l.role==='primary')?.process.hierarchy_id||'',
      // The audience label is left off the site; it stays in agent_attributes.csv.
      attributes:mine(attributesOf).filter(a=>a.attribute!=='audience'),activities:mine(activitiesOf),packages:mine(packagesOf),
      // The sectors that employ the primary occupation, largest share first, as agent_industries.csv orders them.
      industries:mine(industriesOf)};
  });
}
const isMarketplace = d=>d.kind==='Marketplace listing';
// Categories that at least one agent is labeled with, in PCF order, then agents with no process label.
function presentCategories(){
  const ids=CATEGORIES.map(c=>c.hierarchy_id).filter(id=>DATA.some(d=>d.categoryIds.includes(id)));
  return DATA.some(d=>!d.categoryIds.length)?[...ids,NONE]:ids;
}
const agentsWith = id=>id==='All'?DATA:id===NONE?DATA.filter(d=>!d.categoryIds.length):DATA.filter(d=>d.categoryIds.includes(id));
const primaryOf = d=>d.primary||NONE;
const starsOf = d=>Number(d.stars)||0;
const starLabel = n=>n>=1e6?(n/1e6).toFixed(1).replace(/\.0$/,'')+'M':n>=1000?(n/1000).toFixed(n>=10000?0:1).replace(/\.0$/,'')+'k':String(n);
// Position of an agent's stars between the catalog's least and most starred agents, on a log scale.
function starShare(d){
  const logs=DATA.filter(starsOf).map(a=>Math.log10(starsOf(a)));
  const lo=Math.min(...logs),hi=Math.max(...logs);
  return starsOf(d)&&hi>lo?(Math.log10(starsOf(d))-lo)/(hi-lo):0;
}
function shuffled(list){const copy=list.slice();for(let i=copy.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[copy[i],copy[j]]=[copy[j],copy[i]];}return copy;}
function sourceLink(url,label){
  return /^https?:\/\//.test(url)?`<a class="inline-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`:esc(label);
}
function shortUrl(url){const u=new URL(url);const text=u.hostname.replace(/^www\./,'')+u.pathname.replace(/\/$/,'');return text.length>48?text.slice(0,47)+'…':text;}

let activeSpecies='All';
let habitatPaused=false;
const reducedQuery=window.matchMedia('(prefers-reduced-motion: reduce)');
let motionPaused=reducedQuery.matches;
let page=0;
const pageSize=6;
let sortBy='stars',sortDirection=-1;
let activeSection=0;
const sections=$$('.depth-section');
const depths=sections.map(el=>Number(el.dataset.depth));
function navigateToSection(index){
  const section=sections[Math.max(0,Math.min(sections.length-1,index))];
  window.scrollTo({top:section.offsetTop,behavior:reducedQuery.matches?'auto':'smooth'});
}

// Colour a creature by the category being filtered on, so every fish in a filtered view matches the chip.
const shownCategory = d=>activeSpecies!=='All'&&d.categoryIds.includes(activeSpecies)?activeSpecies:primaryOf(d);
function setSpecies(fn){
  activeSpecies=fn;
  $$('.species-chip').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.function===fn)));
  renderCreatures();
}
function renderCreatures(){
  const pool=agentsWith(activeSpecies);
  // Biggest first, so smaller fish stay on top and clickable.
  const shown=shuffled(pool).slice(0,HABITAT_SIZE).sort((a,b)=>starsOf(b)-starsOf(a));
  const narrow=window.innerWidth<580;
  $('#creatures').innerHTML=shown.length?shown.map((d,i)=>{
    const duration=65+(i*11)%49;
    const x=(i*37+7)%95;
    const reverse=i%3===1;
    const progress=reverse?(x+24)/130:(106-x)/130;
    // A steeper curve than plain log, so the few very popular agents stand out from the many with a few thousand stars.
    const grow=starShare(d)**1.4;
    // Marketplace listings have no stars, so they swim at one fixed size with a dashed outline.
    const size=isMarketplace(d)?(narrow?64:96):narrow?36+124*grow:48+232*grow;
    const category=shownCategory(d),style=styleFor(category);
    const stars=starsOf(d)?` · ★ ${starLabel(starsOf(d))}`:isMarketplace(d)?' · marketplace listing':'';
    return `<div class="creature-lane ${reverse?'reverse':''}" data-function="${esc(category)}" style="--y:${2+(i*23)%72}%;--duration:${duration}s;--delay:${-progress*duration}s;--static-x:${x}%;--size:${size.toFixed(1)}px;--bob-duration:${3.1+i%5*.5}s;--bob-delay:${-i*.7}s;--creature-color:${style.color}"><button class="creature${isMarketplace(d)?' marketplace':''}" data-agent="${esc(d.id)}" aria-label="Inspect ${esc(d.name)}, ${esc(categoryName(category))}${starsOf(d)?`, ${starsOf(d)} GitHub stars`:isMarketplace(d)?', AWS Marketplace listing':''}">${fishSVG(category)}<span class="creature-label">${esc(d.name)}${stars}</span></button></div>`;
  }).join(''):`<p class="habitat-empty mono">${DATA.length?'NO AGENT HAS THIS CATEGORY':'THE DAILY COLLECTION HAS NOT PUBLISHED ANY AGENTS YET'}</p>`;
  $$('.creature').forEach(b=>b.addEventListener('click',()=>showSpecimen(b.dataset.agent)));
  $('#habitat-count').textContent=shown.length;
  $('#habitat-pool').textContent=`OF ${pool.length} ${activeSpecies==='All'?'IN THE CATALOG':'WITH THIS CATEGORY'}`;
  $('#habitat-shuffle').hidden=pool.length<=HABITAT_SIZE;
}
function renderHabitat(){
  $('#species-filters').innerHTML=['All',...presentCategories()].map(fn=>`<button class="species-chip" data-function="${esc(fn)}" title="${esc(fn==='All'?'Every agent':categoryName(fn))}" aria-pressed="${fn==='All'}" style="--species-color:${fn==='All'?'#c3d9df':styleFor(fn).color}"><span class="color-dot"></span>${esc(fn==='All'?'All':shortName(fn))}</button>`).join('');
  $$('.species-chip').forEach(b=>b.addEventListener('click',()=>setSpecies(b.dataset.function)));
  renderCreatures();
}

function renderScenery(){
  const kelp=`<path d="M53 231C76 185 25 176 54 134C81 96 36 73 58 28C44 71 98 91 73 137C46 183 88 195 69 231Z"/><path d="M37 231C15 202 40 181 23 152C6 125 30 100 23 78C47 105 25 131 41 153C58 181 31 205 49 231Z"/><path d="M79 231C97 210 72 179 91 157C111 133 89 108 105 79C102 110 132 133 110 163C91 186 116 216 94 231Z"/><path d="M60 230C56 199 70 178 61 163C44 146 59 129 55 110C77 134 60 147 77 167C91 189 67 204 74 231Z"/>`;
  const fan=`<g fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"><path d="M65 232Q62 185 68 152T57 82Q48 54 58 21"/><path d="M64 174Q41 162 30 135T22 86M63 191Q92 179 102 148T111 100M66 146Q91 133 92 98T104 57M59 102Q33 91 27 58M91 112Q115 102 123 80M31 135Q12 129 9 108M100 157Q119 149 126 126M57 59Q79 49 83 25M28 80Q9 71 12 50"/></g><g fill="currentColor"><circle cx="58" cy="21" r="3.4"/><circle cx="104" cy="57" r="3"/><circle cx="83" cy="25" r="3"/><circle cx="12" cy="50" r="2.7"/></g>`;
  const sprigs=`<g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M48 232Q33 202 45 175T43 122M59 232Q71 208 62 183T70 142M70 232Q89 214 82 192T95 155M34 232Q14 214 26 191M78 232Q112 218 105 198"/></g>`;
  const plants=[{x:-2,w:130,h:185,c:'#64cecf',p:kelp,o:.34},{x:6,w:75,h:120,c:'#6094dc',p:sprigs,o:.34},{x:13,w:90,h:154,c:'#a28be8',p:fan,o:.32},{x:23,w:64,h:93,c:'#64cecf',p:kelp,o:.23},{x:37,w:47,h:68,c:'#7a99dd',p:sprigs,o:.26},{x:61,w:61,h:83,c:'#64cecf',p:sprigs,o:.24},{x:73,w:97,h:154,c:'#a28be8',p:fan,o:.35},{x:83,w:74,h:132,c:'#629ddb',p:kelp,o:.33},{x:91,w:124,h:206,c:'#64cecf',p:kelp,o:.36}];
  $('#seabed').innerHTML=`<svg class="seafloor" viewBox="0 0 1200 180" preserveAspectRatio="none" aria-hidden="true"><path d="M0 115Q170 143 320 151T630 162Q870 122 1200 138V180H0Z" fill="#17264b" opacity=".24"/><path d="M0 145Q180 128 340 164Q520 176 720 157Q965 141 1200 158V180H0Z" fill="#121e3d" opacity=".7"/><path d="M0 146Q160 130 340 164M720 157Q965 141 1200 158" stroke="#668bc0" opacity=".11" fill="none"/><ellipse cx="182" cy="174" rx="39" ry="11" fill="#263553" opacity=".4"/><ellipse cx="1008" cy="174" rx="49" ry="12" fill="#263553" opacity=".4"/></svg>`+plants.map((d,i)=>`<svg viewBox="0 0 135 235" style="left:${d.x}%;width:${d.w}px;height:${d.h}px;color:${d.c};opacity:${d.o};animation-duration:${4.5+i*.7}s;animation-delay:${-i*.8}s" aria-hidden="true" fill="currentColor">${d.p}</svg>`).join('');
  let bubbles=$('.habitat-bubbles');
  if(!bubbles){bubbles=document.createElement('div');bubbles.className='habitat-bubbles';bubbles.setAttribute('aria-hidden','true');$('#habitat-ocean').append(bubbles);}
  bubbles.innerHTML=Array.from({length:12},(_,i)=>`<span class="habitat-bubble" style="--bubble-left:${5+(i*31)%92}%;--bubble-size:${2+i%3}px;--bubble-duration:${8+i%5*1.7}s;--bubble-delay:${-i*2.3}s"></span>`).join('');
}

// The last eight creation years, with every earlier year in one first column.
function creationYears(){
  const years=DATA.filter(d=>d.created_on).map(d=>Number(d.created_on.slice(0,4)));
  if(!years.length)return [];
  const last=Math.max(...years),first=Math.max(Math.min(...years),last-7);
  const buckets=[];
  for(let y=first;y<=last;y++)buckets.push({label:y===first&&Math.min(...years)<first?`≤${y}`:String(y),has:d=>{const n=Number(d.created_on.slice(0,4));return y===first?n<=y:n===y;}});
  return buckets;
}
function renderFigures(){
  const tasks=presentCategories();
  // Largest first; agents with no process label are not a category, so they come last.
  const order=tasks.slice().sort((a,b)=>(a===NONE)-(b===NONE)||agentsWith(b).length-agentsWith(a).length);
  const max=Math.max(1,...order.map(t=>agentsWith(t).length));
  $('#findings-tag').textContent=`${DATA.length} AGENTS · ${LABELS} PROCESS LABELS`;
  $('#function-chart').innerHTML=order.map(t=>{const n=agentsWith(t).length;return `<button class="bar-row" data-function="${esc(t)}" aria-label="Explore ${esc(categoryName(t))}: ${agentCount(n)}" title="${esc(categoryName(t))}: primary for ${agentsWith(t).filter(d=>primaryOf(d)===t).length}"><span class="bar-label">${fishSVG(t)}<span>${esc(shortName(t))}</span></span><span class="bar-track"><span class="bar-fill" style="--bar-color:${styleFor(t).color};width:${n/max*100}%"></span></span><span class="bar-number">${n}</span></button>`;}).join('');
  $('#function-axis').innerHTML=`<span>0</span><span>${agentCount(max)}</span>`;
  $$('.bar-row').forEach(b=>b.addEventListener('click',()=>{setSpecies(b.dataset.function);navigateToSection(1);}));
  $('#function-chart').classList.toggle('dense',order.length>9);
  const top=order.find(t=>t!==NONE);
  $('#function-highlight').innerHTML=top?fishSVG(top)+`<span><strong>${esc(categoryName(top))}</strong>The most common category: ${agentsWith(top).length} of ${agentCount(DATA.length)}.</span>`:'';
  const years=creationYears();
  const perYear=year=>DATA.filter(d=>d.created_on&&year.has(d));
  const yearMax=Math.max(1,...years.map(y=>perYear(y).length));
  $('#time-chart').innerHTML=years.map(year=>{
    const agents=perYear(year);
    return `<div class="time-column" style="--total-height:${agents.length/yearMax*85}%" role="img" aria-label="${year.label}: ${agentCount(agents.length)} created">${tasks.map(t=>{
      const n=agents.filter(d=>primaryOf(d)===t).length;
      return n?`<div class="time-segment" title="${year.label} · ${esc(categoryName(t))}: ${n}" style="height:${n/yearMax*85}%;background:${styleFor(t).color}"></div>`:'';
    }).join('')}<span class="cohort-total">${agents.length}</span></div>`;
  }).join('');
  $('#time-labels').innerHTML=years.map(y=>`<span>${esc(y.label)}</span>`).join('');
  $('#time-legend').innerHTML=legend(tasks);
  $('#owner-chart').innerHTML=tasks.map(t=>{
    const agents=agentsWith(t);
    return `<div class="owner-row"><span class="owner-row-label">${esc(shortName(t))}</span><div class="owner-track" role="img" aria-label="${esc(categoryName(t))} publishers: ${PUBLISHERS.map(([kind])=>kind+' '+Math.round(agents.filter(d=>d.kind===kind).length/agents.length*100)+'%').join(', ')}">${PUBLISHERS.map(([kind,color])=>{
      const n=agents.filter(d=>d.kind===kind).length;
      return n?`<span class="owner-segment" style="flex:${n};background:${color}" title="${esc(kind)}: ${n} of ${agents.length}"></span>`:'';
    }).join('')}</div><span class="mix-count mono">${agents.length}</span></div>`;
  }).join('');
  $('#owner-legend').innerHTML=PUBLISHERS.map(([kind,color])=>`<span class="legend-item"><i class="legend-dot" style="background:${color}"></i>${esc(kind)}</span>`).join('');
}

const legend = ids=>ids.map(id=>`<span class="legend-item"><i class="legend-dot" style="background:${styleFor(id).color}"></i>${esc(shortName(id))}</span>`).join('');
// The process groups most agents are labeled with, from data/process_coverage.csv.
const GROUP_ROWS = 14;
function renderProcessGroups(){
  const groups=COVERAGE.filter(p=>p.level==='2').map(p=>({...p,agents:Number(p.agents_primary)+Number(p.agents_secondary)})).filter(p=>p.agents);
  const top=groups.sort((a,b)=>b.agents-a.agents).slice(0,GROUP_ROWS),max=Math.max(1,...top.map(p=>p.agents));
  $('#process-tag').textContent=`${groups.length} of ${COVERAGE.filter(p=>p.level==='2').length} process groups have an agent.`;
  $('#process-chart').style.setProperty('--rows',Math.ceil(top.length/2));
  $('#process-chart').innerHTML=top.map(p=>{
    const color=styleFor(p.hierarchy_id.split('.')[0]+'.0').color;
    return `<div class="occupation-row" title="${esc(p.hierarchy_id)} ${esc(p.name)}: primary for ${p.agents_primary}, secondary for ${p.agents_secondary}"><span class="occupation-label">${esc(p.hierarchy_id)} ${esc(p.name)}</span><span class="occupation-track"><span style="width:${p.agents/max*100}%;background:${color}"></span></span><span class="occupation-number mono">${p.agents}</span></div>`;
  }).join('')||'<p class="habitat-empty mono">NO PROCESS LABELS YET</p>';
}

function getFiltered(){
  const q=$('#catalog-search').value.trim().toLowerCase();
  const fn=$('#catalog-function').value;
  const text=d=>[d.name,d.description,d.publisher,d.kind,...d.categoryIds,...d.categoryIds.map(categoryName)].join(' ').toLowerCase();
  const byName=(a,b)=>a.name.localeCompare(b.name);
  const compare={stars:(a,b)=>starsOf(a)-starsOf(b),created:(a,b)=>a.created_on.localeCompare(b.created_on),name:()=>0}[sortBy];
  return agentsWith(fn).filter(d=>!q||text(d).includes(q)).sort((a,b)=>sortDirection*(compare(a,b)||byName(a,b)));
}
function renderTable(){
  const filtered=getFiltered();
  const totalPages=Math.max(1,Math.ceil(filtered.length/pageSize));
  page=Math.min(page,totalPages-1);
  const rows=filtered.slice(page*pageSize,(page+1)*pageSize);
  $('#catalog-body').innerHTML=rows.map(d=>{const color=styleFor(primaryOf(d)).color;return `<tr style="--row-color:${color}"><td><button class="agent-link" data-agent="${esc(d.id)}">${fishSVG(primaryOf(d))}${esc(d.name)}</button></td><td><span class="function-badge" style="--badge-color:${color}">${{'Product website':'Website','Marketplace listing':'AWS'}[d.kind]||'GitHub'}</span></td><td>${d.categoryIds.map(id=>`<span class="task-tag" title="${esc(categoryName(id))}">${esc(id)} ${esc(shortName(id))}</span>`).join('')||'<span class="task-tag">none</span>'}</td><td>${esc(d.publisher)}</td><td>${starsOf(d)?esc(starLabel(starsOf(d))):'—'}</td><td>${esc(d.created_on||'—')}</td></tr>`;}).join('');
  $('#empty-state').textContent=DATA.length?'No agents match this search. Try another name or category.':'The daily collection has not published any agents yet.';
  $('#empty-state').hidden=filtered.length>0;
  $('#catalog-count').textContent=filtered.length?`${page*pageSize+1}–${Math.min((page+1)*pageSize,filtered.length)} OF ${filtered.length} AGENTS`:'0 AGENTS';
  $('#page-number').textContent=`${page+1} / ${totalPages}`;
  $('#previous-page').disabled=page===0;
  $('#next-page').disabled=page>=totalPages-1;
  for(const key of ['name','stars','created']){
    $(`#sort-${key}`).closest('th').setAttribute('aria-sort',sortBy===key?(sortDirection===1?'ascending':'descending'):'none');
    $(`#sort-${key} span`).textContent=sortBy===key?(sortDirection===1?'↑':'↓'):'↕';
  }
  $$('.agent-link').forEach(b=>b.addEventListener('click',()=>showSpecimen(b.dataset.agent)));
}

const words=value=>value.replaceAll('_',' ');
const occupationTitle=code=>OCCUPATION_TITLES.get(code)||code;
// BLS names its government sector with a long list of what it leaves out; the figures keep the name only.
const sectorName=title=>title.replace(/, excluding .*$/,'');
// Facts the profile's "At a glance" panel leaves out.
function profileRows(d){
  const stated=d.attributes.filter(a=>a.attribute==='industry').map(a=>INDUSTRIES.get(a.value));
  const more=d.listings.filter(l=>l.match_rule!=='identity');
  const low=d.occupationLabel?.job_zone_min,high=d.occupationLabel?.job_zone_max;
  const p=d.publisherRow;
  const rows=[
    ['Publisher type',esc(`${words(p.type)}, from ${PUBLISHER_BASES[p.type_basis]}`)],
    ['Industries of its occupation',d.industries.slice(0,3).map(i=>`${esc(sectorName(i.naics_title))} · ${Math.round(i.employment_share)}% of workers`).join('<br>')],
    ['Stated industry',esc(stated.join(', '))],
    ['Job Zones of its occupations',low&&low!==high&&esc(`${low} to ${high}`)],
    ['Pricing model',d.pricing_model&&esc(d.pricing_model.split(';').join(', '))],
    ['Also listed at',more.map(l=>sourceLink(l.url,shortUrl(l.url))).join('<br>')],
    ['Downloads',d.downloads&&`${Number(d.downloads.value).toLocaleString('en-US')} in the month to ${esc(d.downloads.month)}, over the ${d.packages.length} package${d.packages.length===1?'':'s'} that name this repository`],
    ['First seen',esc(d.first_seen)]
  ];
  return rows.filter(([,value])=>value).map(([label,value])=>`<div><dt>${label}</dt><dd>${value}</dd></div>`).join('');
}

// The agent profile: a header, five tabs and a footer inside #specimen-dialog.
const AP_ICONS={
  external:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M10 5H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5"/></svg>',
  github:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M9 20c-4 1-4-2-6-2m12 4v-4c0-1 .1-1.6-.5-2.2 3.2-.4 6.5-1.6 6.5-7.1 0-1.6-.6-2.8-1.5-3.8.2-.5.7-2-.2-3.8 0 0-1.2-.4-3.9 1.5a13.6 13.6 0 0 0-7 0C5.2.7 4 .9 4 .9c-.9 1.8-.4 3.3-.2 3.8C2.9 5.7 2.3 7 2.3 8.5c0 5.5 3.3 6.7 6.5 7.1-.5.5-.8 1.1-.8 2.2V22" transform="translate(1 0) scale(.9)"/></svg>',
  copy:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M15 8V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h4"/></svg>',
  expand:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5"/></svg>',
  search:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>'
};
let apCurrent=null;
let apDescriptionObserver=null;
const apStatement=(d,no)=>d.statements.find(t=>t.task_no===no);
// `label` is HTML the caller has already escaped; an address that is not a web link shows as plain text.
const apLink=(url,label,cls='')=>/^https?:\/\//i.test(url||'')?`<a class="${cls}" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`:label.replace(/<svg.*?<\/svg>/g,'');
const apBadge=(text,cls='')=>`<span class="ap-badge ${cls}">${esc(text)}</span>`;
const apEmpty=text=>`<div class="ap-empty">${esc(text)}</div>`;
const apTaskButton=no=>`<button type="button" class="ap-task-jump" data-ap-task="${esc(no)}">Task ${esc(no)}</button>`;
function apEvidence(quote,url,no,caption='View source evidence'){
  if(!quote)return '';
  return `<details class="ap-evidence"><summary>${caption}${no?`<span class="ap-evidence-task">TASK ${esc(no)}</span>`:''}</summary><div class="ap-evidence-body"><blockquote>“${esc(quote)}”</blockquote><div class="ap-source">${apLink(url,esc(shortUrl(url)))}${no?`<span>·</span>${apTaskButton(no)}`:''}</div></div></details>`;
}
function apProcessCard(d,c,compact=false){
  const groups=d.groups.filter(g=>g.process.parent_pcf_id===c.pcf_id),t=apStatement(d,c.task_no);
  return `<article class="ap-card"><div class="ap-process-mark" style="background:${styleFor(c.process.hierarchy_id).color}"></div><div class="ap-card-inner"><div class="ap-card-heading-row"><div><div class="ap-badges">${apBadge('APQC '+c.process.hierarchy_id,'purple')}${apBadge(c.role==='primary'?'Primary process':'Secondary process','primary-badge')}</div><h4 class="ap-card-title">${esc(c.process.name)}</h4></div>${!compact?`<span class="ap-confidence">Model score<br><b>${esc(c.confidence)}</b> / 1</span>`:''}</div></div>${compact?'':apEvidence(t?.statement,t?.source_url,c.task_no)}${groups.map(g=>{const gt=apStatement(d,g.task_no);return `<div class="ap-group"><p class="ap-group-title"><code>${esc(g.process.hierarchy_id)}</code>${esc(g.process.name)}</p></div>${compact?'':apEvidence(gt?.statement,gt?.source_url,g.task_no)}`;}).join('')}</article>`;
}
// Each occupation, primary first, with the agent tasks paired with its O*NET tasks.
function apOccupationData(d){
  return [...groupBy(d.occupations.slice().sort((a,b)=>(a.role==='primary'?0:1)-(b.role==='primary'?0:1)),'onet_soc_code')];
}
function apOccupationCard(d,code,pairs,compact=false){
  const zone=OCCUPATIONS.find(r=>r.soc_code===code.slice(0,7))?.job_zone;
  return `<article class="ap-card"><div class="ap-card-inner"><div class="ap-badges">${apBadge(code,'blue')}${apBadge(pairs[0].role==='primary'?'Primary occupation':'Secondary occupation','primary-badge')}</div><h4 class="ap-card-title">${esc(occupationTitle(code))}</h4><p class="ap-card-caption">${pairs.length} task ${pairs.length===1?'match':'matches'}${zone?` · Job Zone ${esc(zone)}`:''}</p></div>${!compact?`<div class="ap-occupation-matches"><p class="ap-section-label">Matched occupational tasks</p>${pairs.map(p=>{const t=apStatement(d,p.task_no);return `<article class="ap-card"><div class="ap-pair">${apBadge('O*NET TASK '+p.onet_task_id,'blue')}<p class="ap-card-title">${esc(ONET_TASKS.get(p.onet_task_id)||p.onet_task_id)}</p></div>${apEvidence(t?.statement,t?.source_url,p.task_no,'View agent task & evidence')}</article>`;}).join('')}</div>${JOB_ZONES[zone]?`<p class="ap-preparation">Job Zone ${esc(zone)} means ${esc(JOB_ZONES[zone])} for this occupation’s work.</p>`:''}`:''}</article>`;
}
function apAttributeCards(d){
  const label=a=>a.attribute==='industry'?['stated industry',INDUSTRIES.get(a.value)]:[words(a.attribute),words(a.value)];
  return d.attributes.map(a=>`<article class="ap-card"><div class="ap-card-inner"><h4 class="ap-card-title">${esc(label(a)[0])} <span class="ap-badge">${esc(label(a)[1])}</span></h4></div>${apEvidence(a.evidence_quote,a.source_url)}</article>`).join('');
}
function apMetadata(d){
  const autonomy=d.attributes.find(a=>a.attribute==='autonomy')?.value;
  const tools=d.attributes.filter(a=>a.attribute==='tool_class').map(a=>words(a.value));
  const zone=d.occupationLabel?.job_zone_primary,industry=d.industries[0];
  const license=d.license==='NOASSERTION'?'Not specified':d.license;
  const rows=[
    ['Publisher',esc(d.publisher)],['Publisher type',esc(words(d.publisherRow.type))],
    ['Repository created',esc(d.created_on)],['GitHub stars',starsOf(d)&&starsOf(d).toLocaleString('en-US')],
    ['Autonomy',autonomy&&esc(words(autonomy))],
    ['Main industry',industry&&`${esc(sectorName(industry.naics_title))}<br>${Math.round(industry.employment_share)}% of its occupation’s workers`],
    ['Preparation level',zone&&`Job Zone ${esc(zone)}<br>${esc(JOB_ZONES[zone])}`],
    ['License',esc(license)],
    ['Tools',tools.length&&`<div class="ap-tools">${tools.map(t=>`<span>${esc(t)}</span>`).join('')}</div>`]
  ];
  return `<aside class="ap-meta"><h3 class="ap-section-label">At a glance</h3><dl>${rows.filter(([,v])=>v).map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl><p class="ap-meta-note">Industry and preparation level describe the agent’s primary occupation. They are not read from the agent’s text.</p></aside>`;
}
function apOverview(d){
  const occupations=apOccupationData(d);
  return `<div class="ap-overview-grid"><div><section class="ap-block"><div class="ap-mini-heading"><h3 class="ap-section-label">Business processes</h3>${d.categories.length?'<button class="ap-text-button" data-ap-go="processes">View evidence</button>':''}</div>${d.categories.map(c=>apProcessCard(d,c,true)).join('')||apEmpty('No process label is supported by the saved text.')}</section><section class="ap-block"><div class="ap-mini-heading"><h3 class="ap-section-label">Connected occupations</h3>${occupations.length?'<button class="ap-text-button" data-ap-go="occupations">View task matches</button>':''}</div>${occupations.slice(0,2).map(([c,p])=>apOccupationCard(d,c,p,true)).join('')||apEmpty('No occupational task matches are recorded.')}${occupations.length>2?`<button class="ap-text-button" data-ap-go="occupations">View all ${occupations.length} occupations</button>`:''}</section><details class="ap-attributes"><summary>How it works · ${d.attributes.length} source-backed attributes</summary><div class="ap-attributes-grid">${apAttributeCards(d)||apEmpty('No attributes are recorded.')}</div></details><details class="ap-attributes"><summary>More record details</summary><dl class="ap-facts">${profileRows(d)}</dl>${apEvidence(d.publisherRow.evidence_quote,d.publisherRow.source_url,undefined,'View publisher evidence')}</details></div>${apMetadata(d)}</div>`;
}
// The labels that point at one task statement. An activity link carries the statement's text as its quote.
function apTaskRelations(d,t){
  return {
    processes:[...d.categories,...d.groups].filter(l=>l.task_no===t.task_no),
    occupations:new Set(d.occupations.filter(l=>l.task_no===t.task_no).map(l=>l.onet_soc_code)).size,
    activities:d.activities.filter(l=>l.evidence_quote===t.statement).length
  };
}
const apIsMapped=r=>r.processes.length||r.occupations||r.activities;
function apTaskCard(d,t){
  const r=apTaskRelations(d,t);
  return `<article class="ap-card ap-task" id="ap-task-${esc(t.task_no)}"><div class="ap-card-inner"><div class="ap-task-top">${apBadge('TASK '+t.task_no)}<span class="ap-task-origin">${t.origin==='source_list'?'Listed by the source':'Found in the source text'}</span></div><p class="ap-task-text">${esc(t.statement)}</p>${apIsMapped(r)?`<div class="ap-task-maps">${r.processes.map(l=>`<button data-ap-go="processes">APQC ${esc(l.process.hierarchy_id)}</button>`).join('')}${r.activities?`<button data-ap-go="activities">${r.activities} work ${r.activities===1?'activity':'activities'}</button>`:''}${r.occupations?`<button data-ap-go="occupations">${r.occupations} linked ${r.occupations===1?'occupation':'occupations'}</button>`:''}</div>`:''}</div><details class="ap-evidence"><summary>Source</summary><div class="ap-evidence-body"><div class="ap-source">${apLink(t.source_url,esc(shortUrl(t.source_url)))}<span>· Copied word for word from the source</span></div></div></details></article>`;
}
function apTasks(){
  return `<h3 class="ap-section-heading">What the agent says it does</h3><p class="ap-section-description">Task statements copied from the agent’s own text. Open a source or follow a mapping to see where it fits.</p><div class="ap-task-toolbar"><label class="ap-search-wrap">${AP_ICONS.search}<input type="search" class="ap-search" id="ap-task-search" placeholder="Search task statements…" aria-label="Search task statements"></label><label class="ap-mapped-label"><input id="ap-mapped" type="checkbox">With mappings only</label></div><p class="ap-results" id="ap-task-results" aria-live="polite"></p><div class="ap-task-list" id="ap-task-list"></div>`;
}
function apProcesses(d){
  return `<h3 class="ap-section-heading">Where the work fits</h3><p class="ap-section-description">Business processes in APQC’s Process Classification Framework 8.0. Each label connects to a task statement and its source.</p>${d.categories.map(c=>apProcessCard(d,c)).join('')||apEmpty('No process label is supported by the saved text.')}<p class="ap-confidence-help">Model scores rank an agent’s process categories. They are not probabilities or measures of how well the agent works.</p>`;
}
function apActivities(d){
  return `<h3 class="ap-section-heading">Work activities</h3><p class="ap-section-description">Detailed Work Activities in O*NET 29.2 that the agent’s text says it performs. Open an activity to see the quote behind it.</p>${d.activities.map(a=>{const t=d.statements.find(t=>t.statement===a.evidence_quote);return `<article class="ap-card"><div class="ap-card-inner">${apBadge(a.dwa_id,'blue')}<h4 class="ap-card-title">${esc(ACTIVITY_TITLES.get(a.dwa_id)||a.dwa_id)}</h4></div>${apEvidence(a.evidence_quote,a.source_url,t?.task_no)}</article>`;}).join('')||apEmpty('No work activities are recorded for this agent.')}`;
}
function apOccupations(d){
  return `<h3 class="ap-section-heading">The occupations behind the tasks</h3><p class="ap-section-description">The agent’s task statements matched to occupational tasks in O*NET 29.2. Open the evidence of a match to compare the two texts.</p>${apOccupationData(d).map(([c,p])=>apOccupationCard(d,c,p)).join('')||apEmpty('No occupational task matches are recorded for this agent.')}`;
}
function apRenderTaskList(){
  const d=apCurrent;
  const q=$('#ap-task-search').value.trim().toLowerCase(),mapped=$('#ap-mapped').checked;
  const rows=d.statements.filter(t=>(!q||t.statement.toLowerCase().includes(q))&&(!mapped||apIsMapped(apTaskRelations(d,t))));
  $('#ap-task-list').innerHTML=rows.map(t=>apTaskCard(d,t)).join('')||apEmpty('No task statements match these filters.');
  $('#ap-task-results').textContent=`${rows.length} of ${d.statements.length} task statements`;
}
function apSwitch(tab,focus=false){
  const root=$('#specimen-details');
  root.querySelectorAll('[role=tab]').forEach(b=>{const selected=b.dataset.apTab===tab;b.setAttribute('aria-selected',String(selected));b.tabIndex=selected?0:-1;if(selected&&focus)b.focus();});
  root.querySelectorAll('[role=tabpanel]').forEach(p=>p.hidden=p.id!=='ap-panel-'+tab);
  root.querySelector('.ap-scroll').scrollTop=0;
}
function showSpecimen(id){
  const d=DATA.find(r=>r.id===id);if(!d)return;
  apCurrent=d;
  const category=primaryOf(d),s=styleFor(category),dialog=$('#specimen-dialog');
  dialog.style.setProperty('--profile-accent',s.color);dialog.style.setProperty('--profile-soft',s.color+'12');
  const tabs=[['overview','Overview',null,apOverview],['tasks','Tasks',d.statements.length,apTasks],['processes','Processes',d.categories.length+d.groups.length,apProcesses],['activities','Work activities',d.activities.length,apActivities],['occupations','Occupations',apOccupationData(d).length,apOccupations]];
  $('#specimen-details').innerHTML=`<div class="ap-topline"><strong>AGENTARIUM</strong><span>/</span><span>AGENT PROFILE</span><span class="ap-id">${esc(d.id.toUpperCase())}</span></div><button type="button" class="ap-expand" id="ap-expand" aria-label="${dialog.classList.contains('expanded')?'Restore popup size':'Expand popup'}" aria-pressed="${dialog.classList.contains('expanded')}">${AP_ICONS.expand}</button><header class="ap-hero"><div class="ap-avatar">${fishSVG(category)}</div><div class="ap-hero-copy"><p class="ap-category">${esc(category===NONE?'No process label':shortName(category))} / ${esc(s.species)}</p><h2 id="specimen-title">${esc(d.name)}</h2><p class="ap-description" id="ap-description">${esc(d.description)}</p><button class="ap-description-toggle" id="ap-description-toggle" aria-expanded="false" aria-controls="ap-description" hidden>Read full description</button></div><div class="ap-actions">${apLink(d.url,AP_ICONS.external+'Homepage','ap-btn primary')}${apLink(d.source_url,(/github\.com/i.test(d.source_url)?AP_ICONS.github+'GitHub':AP_ICONS.external+'Source'),'ap-btn')}</div></header><div class="ap-tabs" role="tablist" aria-label="Agent profile sections">${tabs.map(([id,title,n],i)=>`<button type="button" class="ap-tab" id="ap-tab-${id}" role="tab" data-ap-tab="${id}" aria-controls="ap-panel-${id}" aria-selected="${i===0}" tabindex="${i===0?0:-1}">${title}${n!==null?`<span class="ap-count">${n}</span>`:''}</button>`).join('')}</div><div class="ap-scroll">${tabs.map(([id,,,render],i)=>`<section class="ap-panel" id="ap-panel-${id}" role="tabpanel" aria-labelledby="ap-tab-${id}" tabindex="0" ${i?'hidden':''}>${render(d)}</section>`).join('')}</div><footer class="ap-foot"><p>Each quote is copied from the text the collection saved. It records what the project says the agent does, not a measured capability.</p><button type="button" class="ap-copy" id="ap-copy">${AP_ICONS.copy}<span>Copy profile link</span></button><span class="sr-only" id="ap-copy-status" role="status" aria-live="polite"></span></footer>`;
  apRenderTaskList();
  $('#ap-task-search').addEventListener('input',apRenderTaskList);
  $('#ap-mapped').addEventListener('change',apRenderTaskList);
  $('#ap-expand').addEventListener('click',()=>{const expanded=dialog.classList.toggle('expanded');$('#ap-expand').setAttribute('aria-pressed',String(expanded));$('#ap-expand').setAttribute('aria-label',expanded?'Restore popup size':'Expand popup');});
  $('#ap-copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(location.href);$('#ap-copy span').textContent='Link copied';$('#ap-copy-status').textContent='Profile link copied.';}catch{$('#ap-copy-status').textContent='Copy this profile’s address from your browser.';$('#ap-copy span').textContent='Use browser address';}});
  const url=new URL(location.href);url.searchParams.set('agent',id);history.replaceState(null,'',url);
  if(!dialog.open)dialog.showModal();
  // The description is cut to two lines; the toggle shows only when that hides some of it.
  const description=$('#ap-description'),descriptionToggle=$('#ap-description-toggle');
  if(apDescriptionObserver)apDescriptionObserver.disconnect();
  const measureDescription=()=>{descriptionToggle.hidden=!description.classList.contains('ap-description-open')&&description.scrollHeight<=description.clientHeight+1;};
  descriptionToggle.addEventListener('click',()=>{const expanded=description.classList.toggle('ap-description-open');descriptionToggle.setAttribute('aria-expanded',String(expanded));descriptionToggle.textContent=expanded?'Show less':'Read full description';measureDescription();});
  apDescriptionObserver=new ResizeObserver(measureDescription);apDescriptionObserver.observe(description);measureDescription();
  dialog.querySelector('.dialog-close').focus({preventScroll:true});
}
$('#specimen-details').addEventListener('click',e=>{
  const tab=e.target.closest('[data-ap-tab]'),go=e.target.closest('[data-ap-go]'),jump=e.target.closest('[data-ap-task]');
  if(tab)apSwitch(tab.dataset.apTab);
  if(go)apSwitch(go.dataset.apGo,true);
  if(jump){apSwitch('tasks',true);$('#ap-task-search').value='';$('#ap-mapped').checked=false;apRenderTaskList();const task=document.getElementById('ap-task-'+jump.dataset.apTask);if(task){task.scrollIntoView({block:'center',behavior:'instant'});task.classList.add('ap-highlight');}}
});
$('#specimen-details').addEventListener('keydown',e=>{
  const tab=e.target.closest('[role=tab]');if(!tab)return;
  const tabs=[...$('#specimen-details').querySelectorAll('[role=tab]')],at=tabs.indexOf(tab);
  const next=e.key==='ArrowRight'?(at+1)%tabs.length:e.key==='ArrowLeft'?(at+tabs.length-1)%tabs.length:e.key==='Home'?0:e.key==='End'?tabs.length-1:null;
  if(next!==null){e.preventDefault();apSwitch(tabs[next].dataset.apTab,true);}
});
$('#specimen-dialog').addEventListener('close',()=>{const url=new URL(location.href);url.searchParams.delete('agent');history.replaceState(null,'',url);});

function downloadCSV(){
  const rows=getFiltered();
  const quote=v=>/[",\n\r]/.test(v)?'"'+v.replaceAll('"','""')+'"':v;
  const content=[AGENT_COLUMNS,...rows.map(d=>AGENT_COLUMNS.map(c=>d[c]))].map(row=>row.map(quote).join(',')).join('\n')+'\n';
  const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download='agentarium-agents.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  const toast=$('#toast');toast.textContent=`Downloaded ${rows.length} agents`;toast.classList.add('show');setTimeout(()=>toast.classList.remove('show'),3000);
}

function updateScroll(){
  const position=window.scrollY;
  const max=Math.max(1,document.documentElement.scrollHeight-window.innerHeight);
  const progression=Math.max(0,Math.min(1,position/max));
  document.documentElement.style.setProperty('--ocean-depth',(progression*.84).toFixed(3));
  $('#dive-progress').style.width=(progression*100).toFixed(2)+'%';
  let closest=0,distance=Infinity;
  sections.forEach((section,i)=>{const d=Math.abs(section.getBoundingClientRect().top);if(d<distance){distance=d;closest=i;}});
  activeSection=closest;
  document.body.dataset.tone=sections[closest].dataset.tone||'dark';
  let depth=depths[closest];
  for(let i=0;i<sections.length-1;i++){
    const top=sections[i].offsetTop,next=sections[i+1].offsetTop;
    if(position>=top&&position<=next){const fraction=(position-top)/(next-top);depth=Math.round(depths[i]+(depths[i+1]-depths[i])*fraction);break;}
  }
  $('#depth-value').textContent=String(closest+1).padStart(2,'0');
  $('#depth-label').textContent=sections[closest].dataset.label;
  $('#level-number').textContent=`${String(closest+1).padStart(2,'0')} / ${pad(sections.length)}`;
  $('#next-label').textContent=closest===sections.length-1?'OVERVIEW ↑':'CONTINUE ↓';
  $('#next-depth').setAttribute('aria-label',closest===sections.length-1?'Return to overview':'Continue to '+sections[closest+1].dataset.label);
  const ids=['surface','habitat','functions','functions','functions','functions','functions','functions','functions','catalog','method'];
  $$('.site-header nav a').forEach(a=>{if(a.hash==='#'+ids[closest])a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');});
}

// The introduction has exactly three large ASCII fish. The text forms their bodies.
const asciiCanvas=$('#ascii-fish'),asciiCtx=asciiCanvas.getContext('2d');
let asciiSize={w:0,h:0};
const planktonCanvas=$('#plankton'),planktonCtx=planktonCanvas.getContext('2d');
let planktonSize={w:0,h:0};
function resizeCanvas(canvas,ctx){
  const rect=canvas.getBoundingClientRect();const dpr=Math.min(window.devicePixelRatio||1,1.5);
  canvas.width=Math.round(rect.width*dpr);canvas.height=Math.round(rect.height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);return {w:rect.width,h:rect.height};
}
function resize(){asciiSize=resizeCanvas(asciiCanvas,asciiCtx);planktonSize=resizeCanvas(planktonCanvas,planktonCtx);updateScroll();}
const seeded=(i,k)=>{const v=Math.sin(i*12.9898+k*78.233)*43758.5453;return v-Math.floor(v);};
function drawAscii(t){
  const {w,h}=asciiSize;if(!w||!h)return;
  asciiCtx.clearRect(0,0,w,h);
  const narrow=w<600;
  const fishes=narrow?[{x:.12,y:.12,l:125,c:'#77cfe9',rx:50,ry:13,speed:.48,phase:0},{x:.92,y:.49,l:150,c:'#b6a0f1',rx:45,ry:22,speed:.42,phase:2.3},{x:.25,y:.88,l:110,c:'#84b7f2',rx:65,ry:14,speed:.38,phase:4.8}]:[{x:.18,y:.19,l:210,c:'#77cfe9',rx:Math.min(w*.12,165),ry:26,speed:.43,phase:0},{x:.88,y:.77,l:245,c:'#b6a0f1',rx:Math.min(w*.09,130),ry:28,speed:.36,phase:2.3},{x:.27,y:.83,l:170,c:'#84b7f2',rx:Math.min(w*.17,225),ry:22,speed:.32,phase:4.8}];
  const ramp='.:=+*#%@';
  const font=narrow?7:9;
  const cw=font*.61,ch=font*1.1;
  asciiCtx.font=`${font}px ${getComputedStyle(document.body).getPropertyValue('--mono')}`;
  asciiCtx.textAlign='center';asciiCtx.textBaseline='middle';
  fishes.forEach((f,fi)=>{
    const a=f.l/2;
    const phase=t*f.speed+f.phase;
    const dir=Math.cos(phase)>=0?1:-1;
    const px=f.x*w+Math.sin(phase)*f.rx;
    const py=f.y*h+Math.sin(phase*1.6+fi)*f.ry;
    const turn=.68+Math.abs(Math.cos(phase))*.32;
    const top=Math.floor((py-a*.63)/ch),bottom=Math.ceil((py+a*.63)/ch);
    const left=Math.floor((px-a*1.25)/cw),right=Math.ceil((px+a*1.25)/cw);
    for(let r=top;r<bottom;r++)for(let c=left;c<right;c++){
      let u=((c+.5)*cw-px)/(a*turn)*dir;
      let v=((r+.5)*ch-py)/a;
      v-=Math.sin(t*3.2+u*3+fi)*.018;
      const bodyX=(u-.10)/.84;
      let density=0;
      const ellipse=bodyX*bodyX+Math.pow(v/.43,2);
      if(ellipse<1)density=.25+(1-ellipse)*.65;
      const wag=Math.sin(t*3+fi)*.1;
      if(u<-.58&&u>-1.15){const tail=(-.58-u)/.57;const av=Math.abs(v-wag*tail);if(av<tail*.37&&av>tail*.055)density=.45;}
      if(u>-.23&&u<.38){const dorsal=-.43*Math.sqrt(Math.max(0,1-bodyX*bodyX));const fin=.19*(1-Math.abs(u-.02)/.36);if(v<dorsal&&v>dorsal-fin)density=.36;}
      if(u>-.05&&u<.30&&v>.36&&v<.49-Math.abs(u-.13)*.35)density=.32;
      if(!density)continue;
      const vx=(u-.48)/.28,vy=(v+.025)/.19;
      const face=vx*vx+vy*vy;
      if(face<1)density=.12;
      const eye=Math.pow((u-.54)/.07,2)+Math.pow((v+.035)/.075,2);
      if(eye<1)density=1;
      const glint=Math.pow((u-.17)/.40,2)+Math.pow((v+.24)/.07,2);if(glint<1)density=.75;
      const variation=seeded(c+fi*100,r)*.1;
      const index=Math.min(ramp.length-1,Math.max(0,Math.floor((density+variation)*(ramp.length-1))));
      asciiCtx.fillStyle=f.c;asciiCtx.globalAlpha=(narrow?.4:.64)*(density>.9?1.4:1);
      asciiCtx.fillText(ramp[index],(c+.5)*cw,(r+.5)*ch);
    }
  });asciiCtx.globalAlpha=1;
}
function drawPlankton(t){
  const {w,h}=planktonSize;if(!w||!h)return;
  planktonCtx.clearRect(0,0,w,h);
  const n=w<600?30:65;
  for(let i=0;i<n;i++){
    const x=(seeded(i,1)*w+Math.sin(t*.04+i)*9);
    const y=((seeded(i,2)*h-t*(1.4+seeded(i,3)*2))%h+h)%h;
    planktonCtx.globalAlpha=.08+seeded(i,4)*.18;
    planktonCtx.fillStyle=i%4===0?'#b9a3ff':'#8acdd2';
    const s=i%9===0?1.5:.7;
    planktonCtx.fillRect(x,y,s,s);
  }planktonCtx.globalAlpha=1;
}
let simTime=0,lastFrame=0,lastDraw=0;
function animation(now){
  const dt=lastFrame?Math.min(.05,(now-lastFrame)/1000):0;lastFrame=now;
  if(!motionPaused&&!document.hidden)simTime+=dt;
  if(now-lastDraw>30&&!document.hidden){
    if(window.scrollY<sections[0].offsetHeight)drawAscii(simTime);
    drawPlankton(simTime);lastDraw=now;
  }
  requestAnimationFrame(animation);
}
function applyMotion(){
  document.body.classList.toggle('motion-paused',motionPaused);
}

function renderCatalog(){
  $('#overview-agents').textContent=pad(DATA.length);
  $('#overview-tasks').textContent=pad(STATEMENTS);
  $('#overview-claims').textContent=pad(LABELS);
  presentCategories().forEach(id=>{const option=document.createElement('option');option.value=id;option.textContent=id===NONE?categoryName(id):`${id} ${categoryName(id)}`;$('#catalog-function').append(option);});
  renderHabitat();renderFigures();renderProcessGroups();renderObservationField();renderOccupations();renderAutonomy();renderIndustries();renderUsage();renderTable();
}
function showLoadError(error){
  $('#creatures').innerHTML='<p class="habitat-empty mono">THE CATALOG COULD NOT BE LOADED. PLEASE RELOAD THE PAGE.</p>';
  const toast=$('#toast');toast.textContent=`Could not load the catalog: ${error.message}`;toast.classList.add('show');
  console.error(error);
}

renderScenery();applyMotion();resize();requestAnimationFrame(animation);
loadCatalog().then(()=>{renderCatalog();const requested=new URL(location.href).searchParams.get('agent');if(requested)showSpecimen(requested);},showLoadError);
$('#habitat-shuffle').addEventListener('click',renderCreatures);
reducedQuery.addEventListener('change',e=>{motionPaused=e.matches;applyMotion();});
$('#habitat-pause').addEventListener('click',()=>{habitatPaused=!habitatPaused;$('#habitat-ocean').classList.toggle('is-paused',habitatPaused);$('#habitat-pause').textContent=habitatPaused?'> Resume habitat':'II Pause habitat';$('#habitat-pause').setAttribute('aria-pressed',String(habitatPaused));});
$('#catalog-search').addEventListener('input',()=>{page=0;renderTable();});
$('#catalog-function').addEventListener('change',()=>{page=0;renderTable();});
$('#previous-page').addEventListener('click',()=>{page=Math.max(0,page-1);renderTable();});
$('#next-page').addEventListener('click',()=>{page++;renderTable();});
for(const [key,first] of [['name',1],['stars',-1],['created',-1]])$(`#sort-${key}`).addEventListener('click',()=>{sortDirection=sortBy===key?-sortDirection:first;sortBy=key;page=0;renderTable();});
$('#download-csv').addEventListener('click',downloadCSV);
$$('[data-dialog]').forEach(b=>b.addEventListener('click',()=>$('#'+b.dataset.dialog).showModal()));
$$('dialog').forEach(dialog=>{
  dialog.querySelector('.dialog-close').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
});
$('#next-depth').addEventListener('click',()=>navigateToSection(activeSection===sections.length-1?0:activeSection+1));
$$('a[href^="#"]').forEach(link=>link.addEventListener('click',event=>{
  const target=document.getElementById(link.hash.slice(1));
  const section=target?.closest('.depth-section');
  if(!section)return;
  event.preventDefault();
  if(location.hash!==link.hash)history.pushState(null,'',link.hash);
  // A definition sits far below the top of its section, so the page goes to the definition itself.
  if(target.closest('.definitions'))target.scrollIntoView({behavior:reducedQuery.matches?'auto':'smooth'});
  else navigateToSection(sections.indexOf(section));
  if(link.classList.contains('skip-link')){target.setAttribute('tabindex','-1');target.focus({preventScroll:true});}
}));
window.addEventListener('popstate',()=>{const target=document.getElementById(location.hash.slice(1))||sections[0];const section=target.closest('.depth-section');if(section)navigateToSection(sections.indexOf(section));});
window.addEventListener('scroll',updateScroll,{passive:true});
window.addEventListener('resize',resize,{passive:true});

// Scatter of every GitHub agent: repository creation date across, stars up on a log scale, colour = primary category.
function renderObservationField(){
  const svg=document.querySelector('#field-plot');if(!svg)return;
  const left=58,right=522,top=22,bottom=300;
  const plotted=DATA.filter(d=>d.created_on&&starsOf(d));
  const yearOf=d=>{const t=new Date(d.created_on+'T00:00:00Z');return t.getUTCFullYear()+(t-Date.UTC(t.getUTCFullYear(),0,1))/31557600000;};
  const axis='fill="#7f94ad" font-size="12" font-family="monospace"';
  $('#field-count').textContent=`${agentCount(plotted.length)}`;
  let html='<title>Agents by repository creation date and GitHub stars</title><desc>One point per agent. Horizontal position is the year its repository was created; vertical position is its GitHub stars on a log scale; colour is its primary process category. Select a point to inspect the agent.</desc>';
  if(!plotted.length){
    svg.innerHTML=html+`<text x="290" y="165" text-anchor="middle" ${axis}>NO AGENTS PUBLISHED YET</text>`;
    return;
  }
  const firstYear=Math.floor(Math.min(...plotted.map(yearOf))),lastYear=Math.floor(Math.max(...plotted.map(yearOf)))+1;
  const lowExp=Math.floor(Math.log10(Math.min(...plotted.map(starsOf)))),highExp=Math.ceil(Math.log10(Math.max(...plotted.map(starsOf))));
  // Most agents are recent, so years before the last four share a narrow band at the left.
  const split=Math.max(firstYear,lastYear-4),band=split>firstYear?46:0;
  const x=year=>year<split?left+(year-firstYear)/(split-firstYear)*(band-10):left+band+(year-split)/(lastYear-split)*(right-left-band);
  const y=stars=>bottom-(Math.log10(stars)-lowExp)/(highExp-lowExp)*(bottom-top);
  for(let e=lowExp;e<=highExp;e++){
    html+=`<line x1="${left}" y1="${y(10**e)}" x2="${right}" y2="${y(10**e)}" stroke="#c9d9ec" opacity="${e===lowExp?.22:.07}"/><text x="${left-8}" y="${y(10**e)+3}" text-anchor="end" ${axis}>${starLabel(10**e)}</text>`;
  }
  if(band)html+=`<line x1="${left+band-5}" y1="${top}" x2="${left+band-5}" y2="${bottom}" stroke="#c9d9ec" opacity=".25" stroke-dasharray="2 3"/><text x="${left+(band-10)/2}" y="${bottom+18}" text-anchor="middle" ${axis}>≤${split-1}</text>`;
  for(let year=split;year<lastYear;year++)html+=`<text x="${x(year+.5)}" y="${bottom+18}" text-anchor="middle" ${axis}>${year}</text>`;
  html+=`<text x="${left}" y="${top-8}" ${axis} letter-spacing="1">↑ GITHUB STARS</text><text x="${right}" y="${bottom+38}" text-anchor="end" ${axis} letter-spacing="1">REPOSITORY CREATED →</text>`;
  $('#field-legend').innerHTML=legend(presentCategories());
  for(const d of plotted){
    const cx=x(yearOf(d)).toFixed(1),cy=y(starsOf(d)).toFixed(1),style=styleFor(primaryOf(d));
    html+=`<a href="#" class="observation-point" data-agent="${esc(d.id)}" aria-label="Inspect ${esc(d.name)}, ${starsOf(d)} stars, created ${esc(d.created_on)}"><title>${esc(d.name)} · ★ ${starLabel(starsOf(d))} · ${esc(d.created_on)} · ${esc(categoryName(primaryOf(d)))}</title><circle cx="${cx}" cy="${cy}" r="5" fill="transparent"/><circle cx="${cx}" cy="${cy}" r="2.6" fill="${style.color}" opacity=".85"/></a>`;
  }
  svg.innerHTML=html;
  svg.querySelectorAll('a').forEach(a=>a.addEventListener('click',event=>{event.preventDefault();showSpecimen(a.dataset.agent);}));
}

// Occupation figures, from agent_occupation_labels.csv: each agent counts under its primary occupation.
const OCCUPATION_ROWS = 10;
// The mean annual wage the wage plot's one-line summary splits at. The cut point is this page's, chosen as a round number.
const WELL_PAID = 100000;
const percent = share=>`${(share*100).toFixed(share&&share<.1?1:0)}%`;
const count = n=>Number(n).toLocaleString('en-US');
/** Rows of {label, agents, workers}: each row's share of all agents beside its share of all US workers. */
function renderShares(selector,rows){
  const total=key=>rows.reduce((sum,row)=>sum+row[key],0);
  const agents=total('agents'),workers=total('workers');
  const max=Math.max(...rows.flatMap(row=>[row.agents/agents,row.workers/workers]));
  const bar=share=>`<span style="width:${share/max*100}%"></span>`;
  $(selector).innerHTML=rows.map(row=>{
    const a=row.agents/agents,w=row.workers/workers;
    const detail=`${row.label}: ${agentCount(row.agents)} of ${agents} (${percent(a)}); ${count(row.workers)} of ${count(workers)} US workers (${percent(w)})`;
    return `<div class="occupation-row" title="${esc(detail)}"><span class="occupation-label">${esc(row.label)}</span><span class="usage-track" role="img" aria-label="${esc(detail)}">${bar(a)}${bar(w)}</span><span class="occupation-number mono">${percent(a)} · ${percent(w)}</span></div>`;
  }).join('');
}
function renderOccupations(){
  const labeled=DATA.filter(d=>d.occupationLabel?.occupation_primary).map(d=>d.occupationLabel);
  if(!labeled.length){
    for(const chart of ['occupation','group'])$(`#${chart}-chart`).innerHTML='<p class="habitat-empty mono">NO OCCUPATIONS ARE LINKED YET</p>';
    $('#wage-plot').innerHTML='<text x="270" y="165" text-anchor="middle" fill="#7f94ad" font-size="12" font-family="monospace">NO OCCUPATIONS ARE LINKED YET</text>';
    return;
  }
  const counts=[...groupBy(labeled,'occupation_primary')].map(([code,rows])=>({code,agents:rows.length})).sort((a,b)=>b.agents-a.agents);
  $('#occupation-tag').textContent=`${labeled.length} of ${agentCount(DATA.length)} have one, across ${counts.length} occupations.`;
  // BLS publishes wages and employment by 6-digit SOC code, which pools O*NET occupations such as 15-1299.04.
  const pooled=new Map(OCCUPATIONS.map(o=>[o.soc_code,o]));
  const top=counts.slice(0,OCCUPATION_ROWS);
  $('#occupation-chart').innerHTML=top.map(({code,agents})=>{
    const o=pooled.get(code.slice(0,7));
    const detail=`${code} ${occupationTitle(code)}: ${agentCount(agents)}${o?.annual_mean_wage?` · SOC ${o.soc_code} mean annual wage $${count(o.annual_mean_wage)}`:''}${o?.employment?` · ${count(o.employment)} employed`:''}`;
    return `<div class="occupation-row" title="${esc(detail)}"><span class="occupation-label">${esc(occupationTitle(code))}</span><span class="occupation-track"><span style="width:${agents/top[0].agents*100}%"></span></span><span class="occupation-number mono">${agents}</span></div>`;
  }).join('');

  const pooledAgents=new Map();
  for(const {occupation_primary:code} of labeled)pooledAgents.set(code.slice(0,7),(pooledAgents.get(code.slice(0,7))||0)+1);
  renderWagePlot(pooledAgents,labeled.length);

  const groups=new Map(Object.entries(MAJOR_GROUPS).map(([code,label])=>[code,{label,agents:0,workers:0}]));
  const groupOf=code=>{
    const group=groups.get(code.slice(0,2));
    if(!group)throw new Error(`no major group title for SOC code ${code}`);
    return group;
  };
  for(const label of labeled)groupOf(label.occupation_primary).agents++;
  for(const o of OCCUPATIONS)groupOf(o.soc_code).workers+=Number(o.employment);
  const rows=[...groups.values()].sort((a,b)=>b.agents-a.agents||b.workers-a.workers);
  $('#group-chart').style.setProperty('--rows',Math.ceil(rows.length/2));
  renderShares('#group-chart',rows);
}

let WAGE_POINTS = new Map();
/** One circle per occupation: mean annual wage across, agents with it as primary occupation up, area for US employment. */
function renderWagePlot(agentsBySoc,labeledAgents){
  // An occupation needs a published wage and employment to be placed.
  const plotted=OCCUPATIONS.filter(o=>Number(o.annual_mean_wage)&&Number(o.employment)).map(o=>({soc:o.soc_code,title:o.title,wage:Number(o.annual_mean_wage),workers:Number(o.employment),agents:agentsBySoc.get(o.soc_code)||0}));
  WAGE_POINTS=new Map(plotted.map(o=>[o.soc,o]));
  const sum=(rows,key)=>rows.reduce((total,o)=>total+o[key],0);
  const agents=sum(plotted,'agents'),workers=sum(plotted,'workers');
  const wellPaid=plotted.filter(o=>o.wage>=WELL_PAID);
  $('#wage-headline').textContent=`${percent(sum(wellPaid,'agents')/agents)} of agents describe the work of occupations that pay $${WELL_PAID/1000}k or more. ${percent(sum(wellPaid,'workers')/workers)} of US workers hold those occupations.`;
  $('#wage-tag').textContent=`${agentCount(labeledAgents-agents)} without a published wage ${labeledAgents-agents===1?'is':'are'} left out.`;

  const left=52,right=526,plotTop=16,bottom=204,edge=14;
  const axis='fill="#7f94ad" font-size="12" font-family="monospace"';
  const logs=plotted.map(o=>Math.log10(o.wage));
  const lo=Math.min(...logs),hi=Math.max(...logs);
  const most=Math.max(...plotted.map(o=>o.agents)),maxWorkers=Math.max(...plotted.map(o=>o.workers));
  const x=wage=>left+edge+(Math.log10(wage)-lo)/(hi-lo)*(right-left-2*edge);
  // Square-root scale: most occupations have a handful of agents, and a linear scale would press them into one line.
  const y=n=>bottom-Math.sqrt(n/most)*(bottom-plotTop-edge);
  let html='<title>Occupations by mean annual wage and number of agents</title><desc>One circle per occupation. Horizontal position is its mean annual wage on a log scale; vertical position is the number of agents whose primary occupation it is, on a square-root scale; circle area is its US employment.</desc>';
  for(const n of [0,5,25,50,100,200,500,1000].filter(n=>n<=most))html+=`<line x1="${left}" y1="${y(n)}" x2="${right}" y2="${y(n)}" stroke="#20324826"/><text x="${left-8}" y="${y(n)+4}" text-anchor="end" ${axis}>${n}</text>`;
  for(const wage of [25000,50000,100000,200000])if(Math.log10(wage)>=lo&&Math.log10(wage)<=hi)html+=`<text x="${x(wage)}" y="${bottom+27}" text-anchor="middle" ${axis}>$${wage/1000}k</text>`;
  html+=`<line x1="${x(WELL_PAID)}" y1="${plotTop}" x2="${x(WELL_PAID)}" y2="${bottom}" stroke="#20324855" stroke-dasharray="3 4"/>`;
  html+=`<text x="${left}" y="${plotTop-4}" ${axis} letter-spacing="1">↑ AGENTS (SQUARE-ROOT SCALE)</text><text x="${right}" y="${bottom+42}" text-anchor="end" ${axis} letter-spacing="1">MEAN ANNUAL WAGE →</text>`;
  // Largest first, so small occupations stay visible on top.
  for(const o of plotted.slice().sort((a,b)=>b.workers-a.workers)){
    // Area proportional to employment; the smallest occupations are drawn at a minimum size so they stay visible.
    const r=Math.max(1.5,13*Math.sqrt(o.workers/maxWorkers));
    const label=`${o.title} · ${agentCount(o.agents)} · $${count(o.wage)} mean annual wage · ${count(o.workers)} US workers`;
    html+=`<circle data-soc="${esc(o.soc)}" ${o.agents?'tabindex="0" ':''}role="button" aria-label="${esc(label)}" cx="${x(o.wage).toFixed(1)}" cy="${y(o.agents).toFixed(1)}" r="${r.toFixed(1)}" fill="${o.agents?'#3e7ec8':'#9aa7b6'}" fill-opacity="${o.agents?.45:.18}" stroke="${o.agents?'#3e7ec8':'none'}" stroke-width=".8"><title>${esc(label)}</title></circle>`;
  }
  $('#wage-plot').innerHTML=html;
  // Opens on the occupation with the most agents, as a worked example of how to read a circle.
  showOccupation($(`#wage-plot circle[data-soc="${plotted.find(o=>o.agents===most).soc}"]`));
}
function showOccupation(circle){
  const o=WAGE_POINTS.get(circle.dataset.soc);
  $$('#wage-plot circle.selected').forEach(c=>c.classList.remove('selected'));
  circle.classList.add('selected');
  circle.parentNode.append(circle);
  $('#wage-detail').innerHTML=`<strong>${esc(o.title)}</strong> (SOC ${esc(o.soc)}) · ${agentCount(o.agents)} · $${count(o.wage)} mean wage · ${count(o.workers)} US workers`;
}
$('#wage-plot').addEventListener('click',e=>{const c=e.target.closest('circle[data-soc]');if(c)showOccupation(c);});
$('#wage-plot').addEventListener('keydown',e=>{const c=e.target.closest('circle[data-soc]');if(c&&(e.key==='Enter'||e.key===' ')){e.preventDefault();showOccupation(c);}});

// Titles of the 2018 Standard Occupational Classification major groups, by the first two digits of a SOC code.
const MAJOR_GROUPS = {
  11:'Management',13:'Business and Financial Operations',15:'Computer and Mathematical',17:'Architecture and Engineering',
  19:'Life, Physical, and Social Science',21:'Community and Social Service',23:'Legal',25:'Educational Instruction and Library',
  27:'Arts, Design, Entertainment, Sports, and Media',29:'Healthcare Practitioners and Technical',31:'Healthcare Support',
  33:'Protective Service',35:'Food Preparation and Serving Related',37:'Building and Grounds Cleaning and Maintenance',
  39:'Personal Care and Service',41:'Sales and Related',43:'Office and Administrative Support',45:'Farming, Fishing, and Forestry',
  47:'Construction and Extraction',49:'Installation, Maintenance, and Repair',51:'Production',53:'Transportation and Material Moving'
};
// The five autonomy levels, from most to least user control.
const AUTONOMY_LEVELS = [['operator','#c9d8ec'],['collaborator','#9dbbe0'],['consultant','#6f9bd1'],['approver','#3e7ec8'],['observer','#24487a']];
// From agent_attributes.csv: among agents whose text states an autonomy level, the share at each level.
function renderAutonomy(){
  const levelOf=d=>d.attributes.find(a=>a.attribute==='autonomy')?.value;
  const sources=[['All agents',DATA],['GitHub and websites',DATA.filter(d=>!isMarketplace(d))],['AWS Marketplace',DATA.filter(isMarketplace)]];
  const byCategory=presentCategories().map(t=>[shortName(t),DATA.filter(d=>primaryOf(d)===t)]);
  const row=([label,agents],i,list)=>{
    const counts=AUTONOMY_LEVELS.map(([level])=>agents.filter(d=>levelOf(d)===level).length);
    const total=counts.reduce((sum,n)=>sum+n,0);
    if(!total)return '';
    const shares=AUTONOMY_LEVELS.map(([level],k)=>`${level} ${Math.round(counts[k]/total*100)}%`).join(', ');
    return `<div class="owner-row${list===byCategory&&i===0?' mix-break':''}"><span class="owner-row-label">${esc(label)}</span><div class="owner-track" role="img" aria-label="${esc(label)}, ${agentCount(total)}: ${esc(shares)}">${AUTONOMY_LEVELS.map(([level,color],k)=>counts[k]?`<span class="owner-segment" style="flex:${counts[k]};background:${color}" title="${esc(level)}: ${counts[k]} of ${total}"></span>`:'').join('')}</div><span class="mix-count mono">${total}</span></div>`;
  };
  $('#autonomy-tag').textContent=`${DATA.filter(levelOf).length} of ${agentCount(DATA.length)} state one.`;
  $('#autonomy-chart').innerHTML=sources.map(row).join('')+byCategory.map(row).join('')||'<p class="habitat-empty mono">NO AGENT STATES THIS YET</p>';
  $('#autonomy-legend').innerHTML=AUTONOMY_LEVELS.map(([level,color])=>`<span class="legend-item"><i class="legend-dot" style="background:${color}"></i>${esc(level)}</span>`).join('');
}
// Agent claims beside Claude.ai use, from activity_usage.csv: each O*NET activity's share of all activity claims
// and of Claude.ai use in the Anthropic Economic Index. An empty claude_share was not published.
const USAGE_ROWS = 10;
function renderUsage(){
  const share=(row,key)=>row[key]===''?null:Number(row[key]);
  const top=key=>USAGE.filter(row=>share(row,key)!==null).sort((a,b)=>share(b,key)-share(a,key)).slice(0,USAGE_ROWS);
  const lists=[['MOST CLAIMED BY AGENTS',top('agent_share')],['MOST USED ON CLAUDE',top('claude_share')]];
  const max=Math.max(...lists.flatMap(([,rows])=>rows.flatMap(row=>[share(row,'agent_share'),share(row,'claude_share')])));
  const shown=value=>value===null?'–':value.toFixed(1);
  const bar=value=>`<span style="width:${(value||0)/max*100}%"></span>`;
  const name=row=>row.title.replace(/\.$/,'');
  const line=row=>{
    const agents=share(row,'agent_share'),claude=share(row,'claude_share');
    const detail=`${name(row)}: ${agents}% of agent activity claims (${agentCount(Number(row.agents))}), ${claude===null?'not published for Claude':claude+'% of Claude.ai use'}`;
    return `<div class="occupation-row" title="${esc(detail)}"><span class="occupation-label">${esc(name(row))}</span><span class="usage-track" role="img" aria-label="${esc(detail)}">${bar(agents)}${bar(claude)}</span><span class="occupation-number mono">${shown(agents)} · ${shown(claude)}</span></div>`;
  };
  $('#usage-chart').style.setProperty('--rows',USAGE_ROWS+1);
  $('#usage-chart').innerHTML=lists.map(([heading,rows])=>`<p class="usage-head mono">${heading}</p>`+rows.map(line).join('')).join('');
  $('#usage-month').textContent=new Date(`${USAGE[0].claude_month}-01T00:00:00Z`).toLocaleDateString('en-US',{month:'long',year:'numeric',timeZone:'UTC'});
  const [claimed,used]=lists.map(([,rows])=>rows[0]);
  $('#usage-summary').textContent=`“${name(claimed)}” leads agent claims at ${shown(share(claimed,'agent_share'))}% and is ${shown(share(claimed,'claude_share'))}% of Claude use. “${name(used)}” leads Claude use at ${shown(share(used,'claude_share'))}% and is ${shown(share(used,'agent_share'))}% of agent claims.`;
}
// From agent_industries.csv: each agent counts once, split over the NAICS sectors that employ its primary occupation.
function renderIndustries(){
  const located=DATA.filter(d=>d.industries.length);
  if(!located.length){
    $('#industry-chart').innerHTML='<p class="habitat-empty mono">NO OCCUPATIONS ARE LINKED YET</p>';
    return;
  }
  const sectors=new Map();
  for(const d of located)d.industries.forEach((row,rank)=>{
    if(!sectors.has(row.naics))sectors.set(row.naics,{naics:row.naics,title:sectorName(row.naics_title),agents:0,largest:0});
    const sector=sectors.get(row.naics);
    sector.agents+=Number(row.employment_share)/100;
    if(rank===0)sector.largest++;
  });
  const rows=[...sectors.values()].sort((a,b)=>b.agents-a.agents).slice(0,OCCUPATION_ROWS);
  $('#industry-tag').textContent=`${located.length} of ${agentCount(DATA.length)} have an occupation with BLS industry figures.`;
  $('#industry-chart').innerHTML=rows.map(s=>`<div class="occupation-row" title="NAICS ${esc(s.naics)} ${esc(s.title)}: ${percent(s.agents/located.length)} of agents; the largest sector for ${agentCount(s.largest)}"><span class="occupation-label">${esc(s.title)}</span><span class="occupation-track"><span style="width:${s.agents/rows[0].agents*100}%"></span></span><span class="occupation-number mono">${percent(s.agents/located.length)}</span></div>`).join('');
  // The example is the occupation most agents have as their primary one.
  const [code,agents]=[...groupBy(located.map(d=>d.occupationLabel),'occupation_primary')].sort((a,b)=>b[1].length-a[1].length)[0];
  const [first,second]=DATA.find(d=>d.id===agents[0].agent_id).industries;
  $('#industry-example').textContent=`An agent that does the work of ${occupationTitle(code)}, for example, counts ${Math.round(first.employment_share)}% under ${sectorName(first.naics_title)} and ${Math.round(second.employment_share)}% under ${sectorName(second.naics_title)}.`;
}

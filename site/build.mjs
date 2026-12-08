// Builds the static site into site/dist with the catalog's files copied in unchanged.
import {copyFileSync, mkdirSync, rmSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';

const SITE = dirname(fileURLToPath(import.meta.url));
const DATA = join(SITE, '..', 'data');
const DIST = join(SITE, 'dist');
const STATIC = ['index.html', 'style.css', 'observatory.css', 'app.js', 'favicon.svg'];
// [source under data/, name under dist/data/]
const TABLES = [
  ...['agents', 'listings', 'github_repos', 'aws_listings', 'publishers', 'processes', 'attributes', 'agent_tasks', 'agent_processes', 'agent_attributes', 'agent_activities', 'agent_occupations', 'agent_packages', 'agent_metrics']
    .map(name => [`core/${name}.csv`, `${name}.csv`]),
  ...['occupation_coverage', 'agent_occupation_labels', 'agent_industries', 'process_coverage', 'agent_process_labels', 'activity_usage', 'task_usage']
    .map(name => [`derived/${name}.csv`, `${name}.csv`]),
  ['derived/release.json', 'release.json'],
  ['core/PCF_NOTICE.txt', 'PCF_NOTICE.txt'],
  ['reference/onet/29.2/DWA Reference.txt', 'onet_dwa_reference.txt'],
  ['reference/onet/29.2/Occupation Data.txt', 'onet_occupation_data.txt'],
];

rmSync(DIST, {recursive: true, force: true});
mkdirSync(join(DIST, 'data'), {recursive: true});
for (const file of STATIC) copyFileSync(join(SITE, file), join(DIST, file));
for (const [source, name] of TABLES) copyFileSync(join(DATA, source), join(DIST, 'data', name));
console.log(`site built: ${STATIC.length} files, ${TABLES.length} data files`);

import { execFileSync } from 'node:child_process';
execFileSync('python3', ['-B', 'scripts/rules.py'], {stdio: 'inherit'});

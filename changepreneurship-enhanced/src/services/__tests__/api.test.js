import assert from 'node:assert';
import api from '../api.js';

assert.ok(api);
assert.equal(typeof api.uploadResume, 'function');
console.log('ApiService imported successfully');

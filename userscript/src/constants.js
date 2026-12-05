// All site-specific details live here so a site change is a one-file fix.
export const LEETCODE = {
  checkUrl: /\/submissions\/detail\/([^/]+)\/(?:v\d+\/)?check\/?/,
  graphql: 'https://leetcode.com/graphql',
  metaQuery: 'query($s:String!){question(titleSlug:$s){questionFrontendId title difficulty}}',
};

export const NEETCODE = {
  apiPrefix: 'https://neetcode.io/api/',
  metadataFn: 'getProblemMetadataFunctionHttp',
  runFn: 'runCodeFunctionHttp',
  submitFn: 'executeCodeFunctionHttp',
  callableFn: 'callableFunctionHttp',
  sessionFunctionId: 'saveProblemAttemptSession',
  acceptedStatusId: 3,
  sessionWaitMs: 5000,
};

export const PROBLEM_PATH = /^\/problems\/([^/?#]+)/;
export const LOCK_STALE_MS = 10000;
export const FLUSH_MS = 5000;
export const DEFAULT_BACKEND = 'http://localhost:8000';

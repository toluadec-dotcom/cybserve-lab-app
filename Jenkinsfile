// Settings only. The stages, security gates and release rules live in the shared library.
// No version here: the platform decides which library version every service runs.
@Library('cybserve-pipeline') _

cybservePipeline(
  app:        'lab-app',
  ecrRepo:    'lab02/app',
  gitopsRepo: 'git@github.com:toluadec-dotcom/cybserve-lab-gitops.git',
  cosignKey:  'awskms:///alias/lab02-cosign',
  k6Script:   'perf/load.js'
)

// Settings only. The stages, security gates and release rules live in the shared library.
@Library('cybserve-pipeline@main') _

cybservePipeline(
  app:        'lab-app',
  ecrRepo:    'lab02/app',
  gitopsRepo: 'git@github.com:toluadec-dotcom/cybserve-lab-gitops.git',
  cosignKey:  'awskms:///alias/lab02-cosign',
  k6Script:   'perf/load.js'
)

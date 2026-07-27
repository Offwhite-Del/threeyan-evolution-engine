# Third-party code

This candidate does not vendor third-party source code. Runtime imports are
limited to the Python standard library and the local `industrial_v50` package.

GitHub Actions and Python packaging tools are development infrastructure; they
are not copied into the runtime package. The source private research repository
contains unrelated third-party projects, but none are included here.

The canary documentation references public metadata from
[SWE-bench Lite](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Lite)
and a public
[marshmallow issue and fix](https://github.com/marshmallow-code/marshmallow/issues/1357).
No third-party source code, test patch, dataset row, or repository checkout is
vendored in this package; only hashes, identifiers, aggregate results, and a
reproduction description are recorded.

The public package contains no customer records or private field data. The
referenced upstream projects, dataset authors, and evaluation-tool vendors do
not endorse, sponsor, or certify ThreeYan or its research proposal.

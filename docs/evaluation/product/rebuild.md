# Offline product reproduction

Use `make clean-product-check` from the product checkout. The check compares two temporary single-branch clones at the current committed revision. It requires the dependency caches used by `make setup`, the pinned Python and frontend tools, Chromium and the local media decoders. No owner media, downloaded model weights, earlier submissions or hosted runs are inputs. Temporary files are removed on exit.

The first clone runs the deterministic verification gates, generated proxy playback and a disposable selection workflow with simulated replies. The second builds the web app and runs the Python suite with branch measurement. The separate `make branch-floor` check uses exact counts from the latest local coverage run. It requires at least 95% of Python package branches. It rejects missing and invalid denominators.

Both clones build a wheel and source distribution, the static web app without private content, and the JavaScript and CSS for the two private readers. Compare the complete relative file inventory and SHA-256 of every output. Require clean Git status before setup and after verification. The package build uses the commit timestamp. Other output formats, model results, owner recordings and the competition kit fall outside this comparison.

[Eight checks](../../../evidence/549ca11e4fe3df25ea1c34a3bac944e6e63975250497b6adc3e172fa62165968.txt) cover missing, empty, duplicate and changed outputs, symbolic links, a second checkout path and threshold arithmetic. The full test must run on a committed revision.


The [first run](../../../evidence/ff33567f033eb90e0f78d762235d1021529f6744a2421162d3165b5e24b41486.txt) inherited recursive Make settings. Directory messages contaminated a digest on standard output. The clone now clears parent Make settings. The [second run](../../../evidence/7c1cbca6d5f8d491264bd4e08ec4fdc334246d68421d4e30a39905a3c8656aa8.txt) passed exact CLI output and both disposable media workflows. Its package counter mistook the one-byte `dist/.gitignore` produced by uv for a third distribution. The comparison now checks that marker separately, including its digest. [Nine tests](../../../evidence/e45be053ce2b0b4919c09cf65ab4c43793d6c53be59d06c06af9c1360414e1f6.txt) include changed marker contents. Both failed reports have local temporary paths removed.


## Verified local result at 801bbf7

[Two fresh clones](../../../evidence/c2276cb10294ffac867e03939b06bf79874f098a81f3a14ff2ea5bf3d1950172.txt) produced identical bytes for both Python distributions, the three static files and the JavaScript and CSS bundles for each of the two private readers. All nine product outputs and the separate uv metadata file matched. Both working trees stayed clean. The first clone passed 1,388 Python tests, 94 frontend tests, three proxy checks and one simulated selection workflow. The second independently passed 1,388 Python tests and the branch gate with 1,915 of 1,996 covered (95.94%). Neither clone loaded a model.

This is a single-machine offline result with populated dependency caches. It does not cover a fresh dependency download, end-to-end device inference, physical phones, hosted CI or a new public release. The [selection command](selection.md) test uses a disposable source and a fake dispatch. The [comparison CLI](comparison.md) still requires an exact data-only response.

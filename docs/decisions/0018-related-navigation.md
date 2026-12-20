# 0018 · Explore related lines without extending QA

The [cross-language study](../evaluation/product/meaning.md) preserved every observed concept hit under ordered fill. All absent probes still got a neighbor. Use the model only on explicit request. Do not turn a nearest neighbor into an answer, a relationship, an ingredient listing or a verification.

## Private search

1. Prepare the approved recording or [collection](../library.md). With prior approval for downloading public model files, `make meaning-assets` reads the public MIT [multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) files by revision. `make meaning-verify` works offline with the local files. Do not redistribute these weights with a book.
2. Use `make related-current`, `make related-reviewed` or `make related-collection`. Open the printed private HTML file on a trusted device. Choose a recording number or 0 for the whole shelf. A private session holds a shared withdrawal lock. Close it with Enter before retiring a recording.
3. Enter a phrase in the terminal. Phrases are hidden on interactive terminals. Paste the returned @ code in the library search field. Open a suggested line to hear the source. A code is private and can reveal which speech rows interested the user. Avoid synced clipboards or terminal logs. The reader checks ordering, complete speech identities, index bounds and the source span. The checksum detects accidental changes. It does not authenticate authorship.
4. Use up to 20 phrases of 128 UTF-16 units per session. Blank input exits. The program keeps passage vectors in process memory only. Each result starts with up to five existing concept matches, followed by distinct candidates in score order until five positions are filled. Search codes carry the ordered positions and checksum only. Changing a source or transcript invalidates the code.

The regular search, citations, JSON extract, local archive and answers require no encoder. Neither reader nor local command sends queries to a model service. Browser, terminal, clipboard, swap and operating system retention are outside this tool. The standalone reader has no HTTP server. Severe transcription errors, multiple topics, fragmentary sentences and absent terms can lead to irrelevant passages.

## Verification

Use `make related-test`, `make library-language-test` and `make related-replay` with the development cache. `make related-check` runs five explicit CLI probes and checks the rendered result. The absent probe checks safe presentation of an irrelevant result. It is not a successful answer. The first CLI build exposed a memory allocation failure in the Node bundler. The worker now bounds its thread pools and heap under the same process memory limit. A browser assertion originally looked for an element that the reader removes after integrity validation. It now reads the verified source bytes before checking the rendered quotes and playback.


## Shorter passages

[The second study](../evaluation/product/passages.md) improved archive recall at five from 28/60 to 45/60. Use `make passages-current`, `make passages-reviewed` or `make passages-collection` in step 2 to match parts of longer lines. Each line gets at most one position. The same owner and navigation limits apply. The original commands retain the whole-line method.

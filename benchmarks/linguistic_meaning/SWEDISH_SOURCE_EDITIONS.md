# Swedish source editions for LING002

The [source review for #100](https://github.com/Hugloss/EvalShot/issues/100)
is complete for the restricted local scope. See the [current disposition](#scope-check-for-issue-100)
before using either edition. No cohort has been selected or admitted.

Keep the exact catalog revision and the two selection digests with the
private evidence. Recompute each digest with the catalog owner's procedure
over the complete edition record and both views. Preserve earlier records
on drift and review any new selection separately.

## CoDeRooMor v.01

The [publisher's 13 April 2021 record](https://github.com/spraakbanken/metadata/blob/06dc88877719a56a5a1f4dfedfb79f72bc308393/coderoomor.xml#L3-L26)
identifies v.01 and both CSV views, `CodeRoomor_v01_lemgramView.csv` and
`CodeRoomor_v01_morphemeView.csv`. The [current catalog](https://sprakbanken.se/en/resources/coderoomor)
dates both views to 13 April 2021.

The [publisher metadata](https://github.com/spraakbanken/metadata/blob/5fc3e7e6a36efb9fd466810d67aec196b321059f/yaml/lexicon/coderoomor.yaml#L1-L50)
and [DataCite record 10.23695/0t3q-jw74](https://api.datacite.org/dois/10.23695/0t3q-jw74)
use **v.01** in the title and **1.0** in the description of the same resource.
The [authors' paper, section 6](https://aclanthology.org/2021.nodalida-main.18.pdf#page=6)
uses 1.0 and reports the same 16,230 lemgrams and 4,429 roots.
Keep v.01 as the catalog selection and 1.0 as its descriptive label.
DataCite supplies no separate version value. The shared record cannot
establish that a different file labeled 1.0 is interchangeable.

## Swedish FrameNet 2.0

The [2021 XML record](https://github.com/spraakbanken/metadata/blob/5fc3e7e6a36efb9fd466810d67aec196b321059f/yaml/lexicon/swefn.yaml#L14-L29)
lists 1,195 frames and explicitly names `swefn-2-0` as its successor.
The [2.0 record](https://github.com/spraakbanken/metadata/blob/5fc3e7e6a36efb9fd466810d67aec196b321059f/yaml/lexicon/swefn-2-0.yaml#L12-L27)
lists 1,329 frames and the two selected archives, `swefn-2-0.json.zip` and
`swefn-2-0.tsv.zip`. [Språkbanken](https://sprakbanken.se/en/resources/swefn-2-0)
dates both archives to 16 October 2024 and the catalog update to 22 October.
Verify the archive members separately from the outer files.

The [previous edition, updated 21 December 2021](https://sprakbanken.se/en/resources/swefn) shares
DOI [10.23695/f1sz-0572](https://api.datacite.org/dois/10.23695/f1sz-0572).
DataCite points to `swefn-2-0` and its `Obsoletes` relation repeats the same
DOI. Use the edition, resource slug, dates and archive pair together.

## Before any use

Obtain independent decisions on acquisition, private storage and the intended
use. Review dictionary, coursebook and learner provenance for CoDeRooMor,
and web examples, corpus material, SALDO links and Berkeley FrameNet
contributions for SweFN. Record field restrictions, attribution and retention.
Check provider disclosure, training and publication separately.

After authorization, have the acquisition owner preserve the originals and
verify both views, archive members, lengths, SHA-256 values, schemas, record
alignment and provenance. Count each pair as one source. Independently check
the evidence behind each [readiness form](PROTOCOL_LING002_READINESS.md).
Missing or denied decisions keep the corresponding use blocked.

## Scope check for issue 100

Local verification covered both views of each edition and the associated
receipt and permission records. Each pair counts as one source. The checks
covered edition identity, integrity, schema and alignment. The earlier
discovery status is superseded for this limited review only.

| Edition | Local use | Provider disclosure | Training | Publication of source material |
| --- | --- | --- | --- | --- |
| CoDeRooMor v.01 | Verified with exclusions. Scoring restricted. | Blocked | Blocked | Blocked |
| SweFN 2.0 | Verified with exclusions. Scoring restricted. | Blocked | Blocked | Blocked |

Keep ambiguous records and fields of uncertain provenance out of scoring.
Check the applicable retention limits and field scope before any further use.
The private records remain with their custodians. This status grants no
permission to acquire new material, release data or run an evaluation.

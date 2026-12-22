# Social Care Interoperability Standards

[Social Finance](https://www.socialfinance.org.uk/), [the Open Data Institute](https://theodi.org/) and [Coram](https://www.coram.org.uk/) are working in partnership to develop a social care interoperability standards.


## Standards Website

This GitHub repository is the source for [standard.socialcaredata.io](https://standard.socialcaredata.io) where we document our standards and standardisation process of social care.


## Documents data

Pages and posts have additional properties for organising information that can be used in their Front Matter.

- `reference`: The identifier of this piece of content, could be the same accross serveral versions.
- `status`: Used to indicate the status of a publication, could be `draft`, `alpha`, `beta`, `release candidate`, `stable`, `deprecated`, `archived`. Shown in the "About this version" block. What each status means is set out in [PUB07 Standards Versioning and Status](src/_pages/PUB07-standards-versioning-and-status.md).
- `version`: The version number of a document, for example: `00`, `01`, `02`.
- `related`: Pages to show first in the page's "Related pages" sidebar, as a list of URLs, for example `- /PUB01_person_standard`. Up to `max_links`; remaining slots are filled automatically at build time.
- `related_pages`: Overrides, for this page, the "Related pages" settings in the front matter `defaults:` in `_config.yml`. Settings left out keep their default:
  - `enabled`: Set to `false` to hide the sidebar on this page. The page can still appear in other pages' sidebars.
  - `max_links`: The most links shown (default `5`).
  - `min_links`: With fewer links than this, the sidebar is hidden (default `2`).

  For example:

  ```yaml
  related_pages:
    max_links: 3
  ```

  The sidebar appears wherever `{% include related_pages.html %}` is used, in a layout or in a page.
- `suggest_as_related`: Set to `false` to stop this page being suggested in other pages' "Related pages" sidebars. Posts are not suggested unless this is set to `true`.



## License

Copyright and licensing
: Unless otherwise stated, the content on this website is [© Crown copyright](https://www.nationalarchives.gov.uk/information-management/re-using-public-sector-information/copyright-and-re-use/crown-copyright/) and is made available under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). This means you can copy, publish, distribute, and adapt the content, as long as you follow the terms of the licence (including attribution).

Software and source code
: Any software or source code published on this website is released under the [MIT Licence](https://github.com/socialcaredata/standard/blob/main/LICENSE.MIT), unless otherwise stated in the relevant repository or accompanying documentation.

Third‑party content
: Where content is identified as being owned by a third party, it is subject to the copyright terms specified alongside that content and is not covered by the Open Government Licence.

`SPDX-License-Identifier: MIT OR OGL-UK-3.0`

---
title: Updates
description: The latest information on the programme including working group summaries and newsletters.
regenerate: true
default_filter: all
filters:
  - tag: all
    title: All updates
    description: Every working group minute and newsletter, newest first.
  - tag: MAIS
    title: MAIS Working Group
    description: Minutes from the working group developing data standards for referrals, requests and concerns shared between agencies.
  - tag: Placements
    title: CSC Placements Working Group
    description: Minutes from the working group agreeing a common standard for children’s placement data across local authorities.
  - tag: Newsletter
    title: Newsletter
    description: News, learning and progress from our work to make social care data more interoperable, useful and connected.
# Removed from post titles when a single filter card is selected, e.g. "Meeting 12".
title_prefixes:
  - "MAIS Standards Working Group "
  - "Placements Standards Working Group "
  - "MAIS "
---

<p class="lead">Minutes from our standards working groups, and our newsletter. Choose what you want to see.</p>

{% include tag-filter-card.html posts=site.posts filters=page.filters default=page.default_filter prefixes=page.title_prefixes %}

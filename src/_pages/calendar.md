---
title: Calendar
description: Our upcoming programme events including Working Groups and governance meetings.
tags:
  - Working Group
regenerate: true
default_filter: all
filters:
  - tag: all
    title: All meetings
    description: Every standards working group meeting, newest first.
  - tag: MAIS
    title: MAIS Working Group
    description: Meetings of the working group developing data standards for referrals, requests and concerns shared between agencies.
  - tag: Placements
    title: CSC Placements Working Group
    description: Meetings of the working group agreeing a common standard for children’s placement data across local authorities.
---

Data standards for social care [standards working groups](/standards_working_groups) meetings (find out how to [participate](/standards_working_groups#participation)).

{% include tag-filter-card.html items=site.data.calendar filters=page.filters default=page.default_filter post_type="meeting" post_type_plural="meetings" %}

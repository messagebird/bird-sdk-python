"""Example source for the generated email and email.stats methods.

Each bird:snippet region is harvested for the docs site + README; the keys
match the surface catalog (email.<leaf>, email.stats.<leaf>). Hand-written and type-checked
(pyright includes examples/); nothing regenerates over it.
"""

from bird import Bird

client = Bird()


def email_content() -> None:
    content = client.email.content(
        "em_01krdgeqcxet5s7t44vh8rt9mg", recipient_id="er_01krdgeqcxet5s7t44vh8rt9mg"
    )
    print(content.html, content.text)


def email_recipients() -> None:
    for recipient in client.email.recipients("em_01krdgeqcxet5s7t44vh8rt9mg"):
        print(recipient.id, recipient.subject)


def email_get() -> None:
    message = client.email.get("em_abc123")
    print(message.id, message.status, message.delivered_count)
    print(message.subject, message.subject_recipient_id)


def email_cancel() -> None:
    client.email.cancel("em_abc123")


def email_list() -> None:
    for message in client.email.list(status="delivered"):
        print(message.id)
    page = client.email.list(status="delivered")  # page.data, page.next_cursor
    print(len(page.data), page.next_cursor)


def email_health() -> None:
    health = client.email.health(from_="2026-05-01", to="2026-05-31")
    print(health.status)
    for signal in health.signals:
        print(signal.metric, signal.value, signal.status)


def email_stats_summary() -> None:
    summary = client.email.stats.summary(from_="2026-05-01", to="2026-05-25")
    print(summary.sends_accepted, summary.delivery)


def email_stats_daily() -> None:
    stats = client.email.stats.daily(from_="2026-05-01", to="2026-05-25")
    for point in stats.data:
        print(point.bucket, point.sends_accepted)


def email_stats_hourly() -> None:
    stats = client.email.stats.hourly(
        from_="2026-05-25T00:00:00Z",
        to="2026-05-25T23:59:59Z",
    )
    for point in stats.data:
        print(point.bucket, point.delivery)


def email_stats_byTag() -> None:
    stats = client.email.stats.by_tag(from_="2026-05-01", to="2026-05-25", sort="delivered")
    for row in stats.data:
        print(row)
    print(stats.total)


def email_stats_byCategory() -> None:
    stats = client.email.stats.by_category(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_bySendingIp() -> None:
    stats = client.email.stats.by_sending_ip(
        from_="2026-05-01", to="2026-05-25", sort="bounces.block",
    )
    for row in stats.data:
        print(row)


def email_stats_bySendingDomain() -> None:
    stats = client.email.stats.by_sending_domain(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byRecipientDomain() -> None:
    stats = client.email.stats.by_recipient_domain(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byMailboxProvider() -> None:
    stats = client.email.stats.by_mailbox_provider(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byMailboxProviderRegion() -> None:
    stats = client.email.stats.by_mailbox_provider_region(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byTemplate() -> None:
    stats = client.email.stats.by_template(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byBrand() -> None:
    stats = client.email.stats.by_brand(sort="open_rate", limit=25)
    for row in stats.data:
        print(row)


def email_stats_byLocation() -> None:
    stats = client.email.stats.by_location(
        from_="2026-05-01", to="2026-05-25", group_by="country",
    )
    for row in stats.data:
        print(row)


def email_stats_byClient() -> None:
    stats = client.email.stats.by_client(
        from_="2026-05-01", to="2026-05-25", group_by="email_client",
    )
    for row in stats.data:
        print(row)


def email_stats_byBounceCode() -> None:
    stats = client.email.stats.by_bounce_code(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byComplaintType() -> None:
    stats = client.email.stats.by_complaint_type(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)


def email_stats_byBroadcast() -> None:
    stats = client.email.stats.by_broadcast(from_="2026-05-01", to="2026-05-25")
    for row in stats.data:
        print(row)

def mailbox_list() -> None:
    for mailbox in client.email.mailboxes.list():
        print(mailbox.id, mailbox.address)


def mailbox_create() -> None:
    mailbox = client.email.mailboxes.create(name="Acme Support")
    print(mailbox.id)


def mailbox_get() -> None:
    mailbox = client.email.mailboxes.get("mbx_01krdgeqcxet5s7t44vh8rt9mg")
    print(mailbox.address)


def mailbox_delete() -> None:
    client.email.mailboxes.delete("mbx_01krdgeqcxet5s7t44vh8rt9mg")


def mailbox_restore() -> None:
    mailbox = client.email.mailboxes.restore("mbx_01krdgeqcxet5s7t44vh8rt9mg")
    print(mailbox.id)


def mailbox_resume() -> None:
    mailbox = client.email.mailboxes.resume("mbx_01krdgeqcxet5s7t44vh8rt9mg")
    print(mailbox.state)


def mailbox_forwarding_address_create() -> None:
    mailbox = client.email.mailboxes.forwarding_address.create("mbx_01krdgeqcxet5s7t44vh8rt9mg")
    print(mailbox.forwarding_address)


def mailbox_stats() -> None:
    stats = client.email.mailboxes.stats("mbx_01krdgeqcxet5s7t44vh8rt9mg")
    print(stats.summary)


def mailbox_update() -> None:
    mailbox = client.email.mailboxes.update(
        "mbx_01krdgeqcxet5s7t44vh8rt9mg", name="Billing"
    )
    print(mailbox.name)

def mailbox_receive_rule_list() -> None:
    for rule in client.email.mailboxes.receive_rules.list("mbx_01krdgeqcxet5s7t44vh8rt9mg"):
        print(rule.id, rule.action)


def mailbox_receive_rule_create() -> None:
    rule = client.email.mailboxes.receive_rules.create(
        "mbx_01krdgeqcxet5s7t44vh8rt9mg", action="block", entry="spam.example.com"
    )
    print(rule.id)


def mailbox_receive_rule_delete() -> None:
    client.email.mailboxes.receive_rules.delete(
        "mbx_01krdgeqcxet5s7t44vh8rt9mg", "rrule_01krdgeqcxet5s7t44vh8rt9mg"
    )

def mailbox_thread_list() -> None:
    for thread in client.email.threads.list(mailbox_id="mbx_01krdgeqcxet5s7t44vh8rt9mg"):
        print(thread.id, thread.subject)


def mailbox_thread_get() -> None:
    thread = client.email.threads.get("thr_01krdgeqcxet5s7t44vh8rt9mg")
    print(thread.subject)


def mailbox_thread_update() -> None:
    thread = client.email.threads.update(
        "thr_01krdgeqcxet5s7t44vh8rt9mg", folder="archive"
    )
    print(thread.id)


def mailbox_thread_restore() -> None:
    thread = client.email.threads.restore("thr_01krdgeqcxet5s7t44vh8rt9mg")
    print(thread.id)


def mailbox_thread_delete() -> None:
    client.email.threads.delete("thr_01krdgeqcxet5s7t44vh8rt9mg", permanent=True)

def mailbox_thread_message_list() -> None:
    for message in client.email.threads.messages.list("thr_01krdgeqcxet5s7t44vh8rt9mg"):
        print(message.id, message.subject)


def mailbox_thread_message_get() -> None:
    message = client.email.threads.messages.get(
        "thr_01krdgeqcxet5s7t44vh8rt9mg", "rem_01krdgeqcxet5s7t44vh8rt9mg",
    )
    print(message.subject)


def mailbox_thread_message_body() -> None:
    body = client.email.threads.messages.body(
        "thr_01krdgeqcxet5s7t44vh8rt9mg", "rem_01krdgeqcxet5s7t44vh8rt9mg",
    )
    print(body.html)


def mailbox_thread_message_attachments() -> None:
    result = client.email.threads.messages.attachments(
        "thr_01krdgeqcxet5s7t44vh8rt9mg", "rem_01krdgeqcxet5s7t44vh8rt9mg",
    )
    for attachment in result.data:
        print(attachment.filename, attachment.size)


def mailbox_thread_message_reply() -> None:
    reply = client.email.threads.messages.reply(
        "thr_01krdgeqcxet5s7t44vh8rt9mg", "rem_01krdgeqcxet5s7t44vh8rt9mg",
        text="Thanks for reaching out!",
    )
    print(reply.id)


def email_templates_list() -> None:
    for template in client.email.templates.list(scope="workspace"):
        print(template.slug, template.name)


def email_templates_author() -> None:
    template = client.email.templates.create(
        slug="welcome-email",
        category="transactional",
        source="html",
        languages={
            "en": {
                "subject": "Welcome, {{ first_name }}",
                "preview_text": "Your account is ready",
                "html": "<!DOCTYPE html>\n<html>\n<body>\n<p>Hi {{ first_name }}, thanks for signing up.</p>\n</body>\n</html>\n",
            },
        },
    )
    print(template.id, template.draft_version_id)


def email_templates_languages_get() -> None:
    language = client.email.templates.versions.languages.get(
        "TEMPLATE_ID",
        "DRAFT_VERSION_ID",
        "en",
    )
    if language.content is not None:
        print(language.content.html)


def email_templates_submit() -> None:
    template_id = "TEMPLATE_ID"
    draft_version_id = "DRAFT_VERSION_ID"
    check = client.email.templates.versions.submit(template_id, draft_version_id, validate_only=True)
    for problem in check.errors:
        print(problem.language, problem.field, problem.message)
    if check.valid:
        result = client.email.templates.versions.submit(template_id, draft_version_id)
        if result.version is not None:
            print(result.version.version_number)


def insights_email_competitive_brands_search() -> None:
    # Requires competitive:read permission in the target workspace.
    report = client.email.competitive.brands.search(q="Everlane")
    print(report.model_dump_json())


def insights_email_competitive_watchlist_get() -> None:
    # Requires competitive:read permission in the target workspace.
    report = client.email.competitive.watchlist.get(range=30)
    print(report.model_dump_json())


def insights_email_competitive_watchlist_brands_create() -> None:
    # Requires competitive:write permission in the target workspace.
    matches = client.email.competitive.brands.search(q="Everlane")
    match = next((brand for brand in matches.data if brand.name == "Everlane"), None)
    if match is None:
        raise ValueError("No exact Everlane match")
    entry = client.email.competitive.watchlist.brands.create(brand_id=match.brand_id)
    print(entry.id)


def insights_email_competitive_watchlist_brands_get() -> None:
    # Requires competitive:read permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    report = client.email.competitive.watchlist.brands.get(watchlist_brand_id, range=30)
    print(report.model_dump_json())


def insights_email_competitive_watchlist_brands_sendTime() -> None:
    # Requires competitive:read permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    report = client.email.competitive.watchlist.brands.send_time(watchlist_brand_id, timezone="UTC")
    print(report.model_dump_json())


def insights_email_competitive_watchlist_brands_delete() -> None:
    # Requires competitive:write permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    client.email.competitive.watchlist.brands.delete(watchlist_brand_id)


def insights_email_competitive_watchlist_notable() -> None:
    # Requires competitive:read permission in the target workspace.
    report = client.email.competitive.watchlist.notable(range=30)
    print(report.model_dump_json())


def insights_email_competitive_volumeSeries() -> None:
    # Requires competitive:read permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    report = client.email.competitive.volume_series(range=30, brand_ids=[watchlist_brand_id])
    print(report.model_dump_json())


def insights_email_competitive_pricingEstimate() -> None:
    # Requires competitive:read permission in the target workspace.
    estimate = client.email.competitive.pricing_estimate(operation="watchlist")
    print(estimate.model_dump_json())


def insights_email_competitive_declaration_get() -> None:
    # Requires competitive:read permission in the target workspace.
    declaration = client.email.competitive.declaration.get()
    print(declaration.model_dump_json())


def insights_email_competitive_declaration_suggestions() -> None:
    # Requires competitive:read permission in the target workspace.
    found = client.email.competitive.declaration.suggestions()
    for company in found.suggestions:
        print(company.company_id, company.company_name, company.anchor_domains)


def insights_email_competitive_declaration_set() -> None:
    # Requires competitive:write permission in the target workspace.
    found = client.email.competitive.declaration.suggestions()
    company = next((s for s in found.suggestions if s.company_name == "Acme Group"), None)
    if company is None:
        raise ValueError("Acme Group is not among the suggestions")
    declaration = client.email.competitive.declaration.set(
        status="in_panel",
        company_id=company.company_id,
        anchor_domain=company.anchor_domains[0],
    )
    print(declaration.model_dump_json())


def insights_email_competitive_explore_search() -> None:
    # Requires competitive:read permission in the target workspace.
    found = client.email.competitive.explore.search(q="J Crew")
    for brand in found.brands:
        print(brand.brand_id, brand.name)


def insights_email_competitive_explore_brands_get() -> None:
    # Requires competitive:read permission in the target workspace.
    brand = client.email.competitive.explore.brands.get("7558")
    for d in brand.domains:
        print(d.domain, d.projected_volume)


def insights_email_competitive_explore_companies_brands_list() -> None:
    # Requires competitive:read permission in the target workspace.
    for brand in client.email.competitive.explore.companies.brands.list("5048", limit=25):
        print(brand.brand_id, brand.name)


def insights_email_competitive_explore_industries_brands_list() -> None:
    # Requires competitive:read permission in the target workspace.
    # An industry can hold over a thousand brands; this stops after the first hundred.
    seen = 0
    for brand in client.email.competitive.explore.industries.brands.list("8", limit=100):
        print(brand.brand_id, brand.name)
        seen += 1
        if seen == 100:
            break


def insights_email_competitive_explore_estimate() -> None:
    # Requires competitive:read permission in the target workspace.
    estimate = client.email.competitive.explore.estimate_read(
        operation="measure", domain="e.jcrew.com", metrics=["volume", "placement"]
    )
    if estimate.blocked_by:
        print("the run would be refused:", estimate.blocked_by)
    if estimate.price:
        print(estimate.price.gross_amount)


def insights_email_competitive_explore_domains_measures_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit per metric: price it first with explore.estimate.
    measures = client.email.competitive.explore.domains.measures.get("e.jcrew.com", metrics=["volume", "placement"])
    print(measures.volume, measures.placement)


def insights_email_competitive_explore_domains_overlap_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit per named domain the panel answers for: price it first with explore.estimate.
    overlap = client.email.competitive.explore.domains.overlap.get("mail.jcrew.com", with_=["email.oldnavy.com", "e.loft.com"])
    for row in overlap.data:
        print(row.domain, row.overlap_rate)
    print("not compared:", overlap.missing)


def insights_email_competitive_explore_domains_competing_audiences_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit: price it first with explore.estimate.
    audiences = client.email.competitive.explore.domains.competing_audiences.get("mail.jcrew.com")
    for row in audiences.data:
        print(row.domain, row.overlap_rate)


def insights_email_competitive_explore_research() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit for the whole list: price it first with explore.estimate_read with operation domain_research and the same domains.
    research = client.email.competitive.explore.research(domains=["mail.jcrew.com", "e.jcrew.com", "news.unknown-sender.com"])
    # An average per day, repeated for every domain of a brand: never add rows.
    for row in research.data:
        for brand in row.brands:
            print(row.domain, brand.name, brand.projected_volume_average)


def insights_email_competitive_explore_domains_campaigns_list() -> None:
    # Requires competitive:read permission in the target workspace.
    # Each page is charged one unit: price it first with explore.estimate, then read one page.
    page = client.email.competitive.explore.domains.campaigns.list("e.jcrew.com", limit=25)
    for campaign in page.data:
        print(campaign.id, campaign.subject)
    # The next page is another charged read: pass page.next_cursor as starting_after to buy it.


def insights_email_competitive_explore_campaigns_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit: the campaign list already carries these figures.
    campaign = client.email.competitive.explore.campaigns.get("3914827265")
    print(campaign.subject, campaign.reach)


def insights_email_competitive_explore_campaigns_search() -> None:
    # Requires competitive:read permission in the target workspace.
    # Reads one page, charged one unit: price it first with explore.estimate. Own campaigns
    # are left out, so a page can hold fewer rows than its size.
    page = client.email.competitive.explore.campaigns.search(subject="winter sale", only_commercial=True, limit=25)
    for campaign in page.data:
        print(campaign.sending_domain, campaign.subject)


def insights_email_competitive_explore_ips_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit: price it first with explore.estimate.
    ip = client.email.competitive.explore.ips.get("13.110.210.245")
    print(ip.domains, ip.placement, ip.sample_campaigns)


def insights_email_competitive_explore_ip_ranges_total_get() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit: price it first with explore.estimate.
    total = client.email.competitive.explore.ip_ranges.total.get("13.110.210.0", last_block=255)
    print(total.projected_inbox, total.projected_spam)


def insights_email_competitive_explore_ip_ranges_ips_list() -> None:
    # Requires competitive:read permission in the target workspace.
    # Charged one unit for the whole range: price it first with explore.estimate.
    scan = client.email.competitive.explore.ip_ranges.ips.list("13.110.210.0", last_block=255)
    for row in scan.data or []:
        print(row.ip, row.domains)


def insights_email_competitive_watchlist_brands_campaigns_list() -> None:
    # Requires competitive:read permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    for campaign in client.email.competitive.watchlist.brands.campaigns.list(watchlist_brand_id, range=30, limit=25):
        print(campaign.id)


def insights_email_competitive_watchlist_brands_campaigns_get() -> None:
    # Requires competitive:read permission in the target workspace.
    watchlist = client.email.competitive.watchlist.get(range=30)
    entry = next((row for row in watchlist.data if row.name == "Everlane" and row.watchlist_brand_id), None)
    if entry is None or entry.watchlist_brand_id is None:
        raise ValueError("Add Everlane to the watchlist first")
    watchlist_brand_id = entry.watchlist_brand_id
    campaign_id = None
    for campaign in client.email.competitive.watchlist.brands.campaigns.list(watchlist_brand_id, range=30, limit=1):
        campaign_id = campaign.id
        break
    if campaign_id is None:
        raise ValueError("No captured campaigns")
    report = client.email.competitive.watchlist.brands.campaigns.get(watchlist_brand_id, campaign_id)
    print(report.model_dump_json())


def insights_email_inboxInsights_domains_list() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    for domain in client.email.inbox_insights.domains.list(limit=25):
        print(domain.domain, domain.monitored)


def insights_email_inboxInsights_domains_update() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.domains.update(sending_domain, monitored=False)
    print(report.monitored)


def insights_email_inboxInsights_domainMonitoring_upsert() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    result = client.email.inbox_insights.domain_monitoring.upsert()
    print(result.outcome, result.domain)


def insights_email_inboxInsights_placement() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.placement(sending_domain=sending_domain)
    print(report.model_dump_json())


def insights_email_inboxInsights_authentication() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.authentication(sending_domain=sending_domain)
    print(report.model_dump_json())


def insights_email_inboxInsights_complaints() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.complaints(sending_domain=sending_domain)
    print(report.model_dump_json())


def insights_email_inboxInsights_spamTraps() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.spam_traps(sending_domain=sending_domain)
    print(report.model_dump_json())


def insights_email_inboxInsights_blocklists() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.blocklists(sending_domain=sending_domain)
    print(report.model_dump_json())


def insights_email_inboxInsights_benchmarks_industry() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.benchmarks.industry(sending_domain=sending_domain)
    print(report.model_dump_json())


def email_stats_query() -> None:
    stats = client.email.stats.query(
        from_="2026-09-23",
        to="2026-09-24",
        metrics=["delivered", "bounce_rate"],
        group_by="recipient_domain",
        grain="week",
        limit=25,
    )
    for group in stats.data:
        print(group.dimensions, group.metrics, group.series)


def seed_tests_configuration_get() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.seed_tests.configuration.get(sending_domain=sending_domain)
    print(report.model_dump_json())


def seed_tests_preview() -> None:
    # Requires inbox_insights:read permission in the target workspace. Spends no allowance.
    preview = client.email.inbox_insights.seed_tests.preview(
        sending_domain="mail.example.com",
        list_type="private",
        engagement_profile="all",
        regions=["Primary Webmail", "Europe - UK"],
    )
    for provider in preview.providers:
        print(provider.mailbox_provider, provider.seed_count)


def seed_tests_list() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    report = client.email.inbox_insights.seed_tests.list(sending_domain=sending_domain)
    print(report.model_dump_json())


def seed_tests_get() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    test = client.email.inbox_insights.seed_tests.get("91901", sending_domain="mail.example.com")
    print(test.model_dump_json())


def seed_tests_create() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    import os

    idempotency_key = os.getenv("IDEMPOTENCY_KEY")
    if not idempotency_key:
        raise ValueError("Set IDEMPOTENCY_KEY to a unique key for this registration and retain it for retries")
    sending_domain = None
    for domain in client.email.inbox_insights.domains.list(search="mail.example.com"):
        if domain.domain == "mail.example.com":
            sending_domain = domain.domain
            break
    if sending_domain is None:
        raise ValueError("Verify mail.example.com in this workspace first")
    configuration = client.email.inbox_insights.seed_tests.configuration.get(sending_domain=sending_domain)
    pool = next((choice for choice in configuration.list_types if choice.available), None)
    profile = next((choice for choice in configuration.engagement_profiles if choice.available), None)
    if pool is None or profile is None or not configuration.regions:
        raise ValueError("No seed-test options available")

    report = client.email.inbox_insights.seed_tests.create(sending_domain=sending_domain, list_type=pool.value, engagement_profile=profile.value, regions=[configuration.regions[0].value], options={"idempotency_key": idempotency_key})
    print(report.model_dump_json())


def seeding_settings_get() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    settings = client.email.seeding.settings.get()
    print(settings.model_dump_json())


def seeding_settings_update() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    current = client.email.seeding.settings.get()
    settings = client.email.seeding.settings.update(
        expected_revision=current.revision,
        enabled=True,
        list_type="private",
        engagement_profile="all",
        regions=["North America - US"],
    )
    print(settings.model_dump_json())


def seeding_address_rotate() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    current = client.email.seeding.settings.get()
    settings = client.email.seeding.address.rotate(expected_revision=current.revision)
    print(settings.model_dump_json())


def seeding_runs_list() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    for run in client.email.seeding.runs.list(source_email_id="em_01krdgeqcxet5s7t44vh8rt9mg"):
        print(run.model_dump_json())


def seeding_runs_get() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    run = client.email.seeding.runs.get("esrun_01krdgeqcxet5s7t44vh8rt9mg")
    print(run.model_dump_json())


def seeding_runs_cancel() -> None:
    # Requires inbox_insights:write permission in the target workspace.
    run = client.email.seeding.runs.cancel("esrun_01krdgeqcxet5s7t44vh8rt9mg")
    print(run.model_dump_json())


def seeding_sources_list() -> None:
    # Requires inbox_insights:read permission in the target workspace.
    for source in client.email.seeding.sources.list(source_email_id="em_01krdgeqcxet5s7t44vh8rt9mg"):
        print(source.model_dump_json())


def email_blocks_list() -> None:
    # Requires email_management:read permission in the target workspace.
    for block in client.email.blocks.list(q="footer", archived=False):
        print(block.id, block.name, block.source_language)


def email_blocks_get() -> None:
    # Requires email_management:read permission in the target workspace.
    block = client.email.blocks.get("ebl_01krdgeqcxet5s7t44vh8rt9mg")
    print(block.name, block.revision, block.archived_at)


def email_blocks_create() -> None:
    # Requires email_management:write permission in the target workspace.
    section = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tbody><tr>'
        '<td lang="en" style="font-family: Arial, sans-serif; font-size: 14px; font-style: normal; font-weight: normal; '
        'line-height: 20px; letter-spacing: normal; text-align: left; text-transform: none; color: #333333; margin: 0; padding: 16px;">'
        '<p style="margin: 0;">Offer valid until {{ expiry_date }}.</p></td></tr></tbody></table>'
    )
    block = client.email.blocks.create(
        name="Legal footer",
        source_language="en",
        fragment={"serializer_version": 2, "fragment_html": section},
    )
    print(block.id, block.revision)


def email_blocks_update() -> None:
    # Requires email_management:write permission in the target workspace.
    current = client.email.blocks.get("ebl_01krdgeqcxet5s7t44vh8rt9mg")
    block = client.email.blocks.update(current.id, revision=current.revision, archived=True)
    print(block.archived_at)


def email_blocks_duplicate() -> None:
    # Requires email_management:write permission in the target workspace.
    source = client.email.blocks.get("ebl_01krdgeqcxet5s7t44vh8rt9mg")
    copy = client.email.blocks.duplicate(source.id, revision=source.revision, name="Legal footer (EU)")
    print(copy.id)


def email_blocks_validate() -> None:
    # Requires email_management:read permission in the target workspace.
    section = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tbody><tr>'
        '<td lang="en" style="font-family: Arial, sans-serif; font-size: 14px; font-style: normal; font-weight: normal; '
        'line-height: 20px; letter-spacing: normal; text-align: left; text-transform: none; color: #333333; margin: 0; padding: 16px;">'
        '<p style="margin: 0;">Offer valid until {{ expiry_date }}.</p></td></tr></tbody></table>'
    )
    result = client.email.blocks.validate(
        language="en",
        fragment={"serializer_version": 2, "fragment_html": section},
    )
    print(result.text)


def email_blocks_publish() -> None:
    # Requires email_management:write permission in the target workspace.
    block_id = "ebl_01krdgeqcxet5s7t44vh8rt9mg"
    draft = client.email.blocks.languages.get(block_id, "en")
    submission = client.email.blocks.publish(
        block_id,
        languages=[{"language": "en", "revision": draft.revision}],
    )
    print(submission.status, submission.published_revisions)


def email_blocks_languages_list() -> None:
    # Requires email_management:read permission in the target workspace.
    languages = client.email.blocks.languages.list("ebl_01krdgeqcxet5s7t44vh8rt9mg")
    for language in languages.data:
        print(language.language, language.revision, language.published_revision_id)


def email_blocks_languages_get() -> None:
    # Requires email_management:read permission in the target workspace.
    draft = client.email.blocks.languages.get("ebl_01krdgeqcxet5s7t44vh8rt9mg", "en")
    print(draft.authoring_mode, draft.revision, draft.fragment.fragment_html)


def email_blocks_languages_set() -> None:
    # Requires email_management:write permission in the target workspace.
    section = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tbody><tr>'
        '<td lang="fr" style="font-family: Arial, sans-serif; font-size: 14px; font-style: normal; font-weight: normal; '
        'line-height: 20px; letter-spacing: normal; text-align: left; text-transform: none; color: #333333; margin: 0; padding: 16px;">'
        "<p style=\"margin: 0;\">Offre valable jusqu'au {{ expiry_date }}.</p></td></tr></tbody></table>"
    )
    draft = client.email.blocks.languages.set(
        "ebl_01krdgeqcxet5s7t44vh8rt9mg",
        "fr",
        revision=0,
        fragment={"serializer_version": 2, "fragment_html": section},
    )
    print(draft.revision)


def email_blocks_languages_delete() -> None:
    # Requires email_management:write permission in the target workspace.
    client.email.blocks.languages.delete("ebl_01krdgeqcxet5s7t44vh8rt9mg", "fr")


def email_blocks_languages_revisions_list() -> None:
    # Requires email_management:read permission in the target workspace.
    for revision in client.email.blocks.languages.revisions.list("ebl_01krdgeqcxet5s7t44vh8rt9mg", "en"):
        print(revision.id, revision.version_number, revision.published_at)


def email_blocks_languages_revisions_get() -> None:
    # Requires email_management:read permission in the target workspace.
    revision = client.email.blocks.languages.revisions.get(
        "ebl_01krdgeqcxet5s7t44vh8rt9mg",
        "en",
        "ebr_01krdgeqcxet5s7t44vh8rt9mg",
    )
    print(revision.version_number, revision.fragment.fragment_html)


def email_stats_unsubscribes() -> None:
    stats = client.email.stats.unsubscribes(from_="2026-12-01", to="2026-12-28")
    for row in stats.data:
        print(row.topic_name or "All marketing", row.unsubscribes)


def email_topics_list() -> None:
    for topic in client.email.topics.list():
        print(topic.id, topic.name, topic.default, topic.opt_out_count)


def email_topics_get() -> None:
    topic = client.email.topics.get("etp_01krdgeqcxet5s7t44vh8rt9mg")
    print(topic.name, topic.opt_out_count, topic.opt_in_count)


def email_topics_create() -> None:
    topic = client.email.topics.create(
        name="Product newsletter",
        description="Monthly product releases and roadmap updates.",
        default="subscribed",
        one_click="topic",
        visibility="public",
    )
    print(topic.id, topic.name)


def email_topics_update() -> None:
    topic = client.email.topics.update(
        "etp_01krdgeqcxet5s7t44vh8rt9mg",
        description="Monthly release notes and roadmap updates.",
        one_click="topic",
    )
    print(topic.id, topic.description)


def email_topics_archive() -> None:
    topic = client.email.topics.archive("etp_01krdgeqcxet5s7t44vh8rt9mg")
    print(topic.id, topic.archived_at)


def email_topics_unarchive() -> None:
    topic = client.email.topics.unarchive("etp_01krdgeqcxet5s7t44vh8rt9mg")
    print(topic.id, topic.archived_at)


def email_topics_validate_recipient() -> None:
    check = client.email.topics.validate_recipient(
        "etp_01krdgeqcxet5s7t44vh8rt9mg",
        email="alex@example.com",
    )
    print(check.eligible, check.reason)

from __future__ import annotations

from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.email_competitive_explore_brands_gen import AsyncEmailCompetitiveExploreBrands, EmailCompetitiveExploreBrands
from bird.resources.email_competitive_explore_campaigns_gen import (
    AsyncEmailCompetitiveExploreCampaigns,
    EmailCompetitiveExploreCampaigns,
)
from bird.resources.email_competitive_explore_companies_brands_gen import (
    AsyncEmailCompetitiveExploreCompaniesBrands,
    EmailCompetitiveExploreCompaniesBrands,
)
from bird.resources.email_competitive_explore_domains_campaigns_gen import (
    AsyncEmailCompetitiveExploreDomainsCampaigns,
    EmailCompetitiveExploreDomainsCampaigns,
)
from bird.resources.email_competitive_explore_domains_competing_audiences_gen import (
    AsyncEmailCompetitiveExploreDomainsCompetingAudiences,
    EmailCompetitiveExploreDomainsCompetingAudiences,
)
from bird.resources.email_competitive_explore_domains_measures_gen import (
    AsyncEmailCompetitiveExploreDomainsMeasures,
    EmailCompetitiveExploreDomainsMeasures,
)
from bird.resources.email_competitive_explore_domains_overlap_gen import (
    AsyncEmailCompetitiveExploreDomainsOverlap,
    EmailCompetitiveExploreDomainsOverlap,
)
from bird.resources.email_competitive_explore_gen import AsyncEmailCompetitiveExploreBase, EmailCompetitiveExploreBase
from bird.resources.email_competitive_explore_industries_brands_gen import (
    AsyncEmailCompetitiveExploreIndustriesBrands,
    EmailCompetitiveExploreIndustriesBrands,
)
from bird.resources.email_competitive_explore_ip_ranges_ips_gen import (
    AsyncEmailCompetitiveExploreIpRangesIps,
    EmailCompetitiveExploreIpRangesIps,
)
from bird.resources.email_competitive_explore_ip_ranges_total_gen import (
    AsyncEmailCompetitiveExploreIpRangesTotal,
    EmailCompetitiveExploreIpRangesTotal,
)
from bird.resources.email_competitive_explore_ips_gen import AsyncEmailCompetitiveExploreIps, EmailCompetitiveExploreIps


class EmailCompetitiveExploreCompanies:
    def __init__(self, client: SyncAPIClient) -> None:
        self.brands = EmailCompetitiveExploreCompaniesBrands(client)


class AsyncEmailCompetitiveExploreCompanies:
    def __init__(self, client: AsyncAPIClient) -> None:
        self.brands = AsyncEmailCompetitiveExploreCompaniesBrands(client)


class EmailCompetitiveExploreDomains:
    def __init__(self, client: SyncAPIClient) -> None:
        self.campaigns = EmailCompetitiveExploreDomainsCampaigns(client)
        self.competing_audiences = EmailCompetitiveExploreDomainsCompetingAudiences(client)
        self.measures = EmailCompetitiveExploreDomainsMeasures(client)
        self.overlap = EmailCompetitiveExploreDomainsOverlap(client)


class AsyncEmailCompetitiveExploreDomains:
    def __init__(self, client: AsyncAPIClient) -> None:
        self.campaigns = AsyncEmailCompetitiveExploreDomainsCampaigns(client)
        self.competing_audiences = AsyncEmailCompetitiveExploreDomainsCompetingAudiences(client)
        self.measures = AsyncEmailCompetitiveExploreDomainsMeasures(client)
        self.overlap = AsyncEmailCompetitiveExploreDomainsOverlap(client)


class EmailCompetitiveExploreIndustries:
    def __init__(self, client: SyncAPIClient) -> None:
        self.brands = EmailCompetitiveExploreIndustriesBrands(client)


class AsyncEmailCompetitiveExploreIndustries:
    def __init__(self, client: AsyncAPIClient) -> None:
        self.brands = AsyncEmailCompetitiveExploreIndustriesBrands(client)


class EmailCompetitiveExploreIpRanges:
    def __init__(self, client: SyncAPIClient) -> None:
        self.total = EmailCompetitiveExploreIpRangesTotal(client)
        self.ips = EmailCompetitiveExploreIpRangesIps(client)


class AsyncEmailCompetitiveExploreIpRanges:
    def __init__(self, client: AsyncAPIClient) -> None:
        self.total = AsyncEmailCompetitiveExploreIpRangesTotal(client)
        self.ips = AsyncEmailCompetitiveExploreIpRangesIps(client)


class EmailCompetitiveExplore(EmailCompetitiveExploreBase):
    def __init__(self, client: SyncAPIClient) -> None:
        super().__init__(client)
        self.brands = EmailCompetitiveExploreBrands(client)
        self.campaigns = EmailCompetitiveExploreCampaigns(client)
        self.companies = EmailCompetitiveExploreCompanies(client)
        self.domains = EmailCompetitiveExploreDomains(client)
        self.industries = EmailCompetitiveExploreIndustries(client)
        self.ips = EmailCompetitiveExploreIps(client)
        self.ip_ranges = EmailCompetitiveExploreIpRanges(client)


class AsyncEmailCompetitiveExplore(AsyncEmailCompetitiveExploreBase):
    def __init__(self, client: AsyncAPIClient) -> None:
        super().__init__(client)
        self.brands = AsyncEmailCompetitiveExploreBrands(client)
        self.campaigns = AsyncEmailCompetitiveExploreCampaigns(client)
        self.companies = AsyncEmailCompetitiveExploreCompanies(client)
        self.domains = AsyncEmailCompetitiveExploreDomains(client)
        self.industries = AsyncEmailCompetitiveExploreIndustries(client)
        self.ips = AsyncEmailCompetitiveExploreIps(client)
        self.ip_ranges = AsyncEmailCompetitiveExploreIpRanges(client)

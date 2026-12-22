# Works out each page's "Related pages" list at build time and stores it as
# page.related_links ([{url, title, label, code}]) for
# _includes/related_pages.html. Lists are worked out only for pages that
# include it (in their content or any of their layouts); any page can be
# suggested.
#
# For each page that shows the list:
#   1. Editor picks first, in the order listed in the page's front matter:
#        related:
#          - /PUB01_person_standard
#          - /UC09_multi_agency_enquiries
#   2. Remaining slots (up to max_links) are filled automatically: candidates
#      are scored on text similarity, links, shared tags and reverse editor
#      picks, weak matches are dropped, and the rest
#      are picked with MMR so the list is varied.
#   3. Pages with fewer than min_links get no list.
#
# `related_pages:` settings (enabled, max_links, min_links) come from, in
# order: Settings::CONFIG_DEFAULTS, the front matter `defaults:` in
# _config.yml that apply to the page, then the page's own front matter, which
# overrides any of them, for example `related_pages: {enabled: false}` hides
# its list (it can still be suggested) and `related_pages: {max_links: 3}`
# shortens it.
# `suggest_as_related: false` stops a page being suggested (posts are not
# suggested unless it is true). Scoring constants are in Settings below. Run
# `jekyll build --verbose` to log each page's scores.

require "set"
require_relative "standard_metadata"
require_relative "breadcrumb_pages"
require_relative "related_pages/page_rules"
require_relative "related_pages/text_index"
require_relative "related_pages/link_graph"
require_relative "related_pages/tag_index"
require_relative "related_pages/scorer"

module Jekyll
  module RelatedPages
    class Settings
      # Scoring and selection tuning.
      WEIGHTS = {
        "text"   => 0.5,  # TF-IDF similarity of the page text
        "links"  => 0.25, # pages link to each other, or are linked from the same pages
        "tags"   => 0.1, # shared tags, rare tags counting more
        "editor" => 0.15   # an editor listed this page as related the other way round
      }.freeze
      MIN_SCORE           = 0.35 # automatic suggestions scoring below this are dropped
      TEXT_SCALE_FLOOR    = 0.1  # a page's best text match below this is not scaled up to 1
      MMR_LAMBDA          = 0.7  # 1 = relevance only, 0 = variety only
      MAX_SAME_TYPE       = 3    # at most this many of one label (e.g. Use Cases)
      MAX_POSTS           = 1
      GENERIC_TAGS        = ["Publication", "Use Case", "Programme"].freeze # page-type tags that count for almost nothing

      # Used when neither the front matter defaults in _config.yml nor the
      # page's own front matter set a `related_pages:` value.
      CONFIG_DEFAULTS = {
        "enabled"   => true,
        "max_links" => 5,
        "min_links" => 2
      }.freeze

      attr_reader :enabled, :max_links, :min_links

      def initialize(values = {})
        values = CONFIG_DEFAULTS.merge(values)

        @enabled   = values["enabled"] != false
        @max_links = values["max_links"].to_i
        @min_links = values["min_links"].to_i
      end

      # A page's settings. Jekyll deep-merges front matter defaults into posts
      # but not into pages (a page's own `related_pages:` replaces the default
      # one whole), so the defaults are merged in here.
      def self.for_page(doc, site, &warn)
        defaults = site.frontmatter_defaults.all(doc.relative_path, doc.type)["related_pages"]
        new(checked(defaults, "_config.yml defaults", &warn)
              .merge(checked(doc.data["related_pages"], doc.relative_path, &warn)))
      end

      # The `related_pages:` hash, without (and warning about) anything else.
      def self.checked(config, source)
        return {} if config.nil?

        unless config.is_a?(Hash)
          yield "#{source}: related_pages must be a list of settings, for example `enabled: false`; ignored"
          return {}
        end
        unknown = config.keys - CONFIG_DEFAULTS.keys
        yield "#{source}: unknown related_pages setting #{unknown.join(', ')}; ignored" unless unknown.empty?
        config.slice(*CONFIG_DEFAULTS.keys)
      end

      def weights;             WEIGHTS;             end
      def min_score;           MIN_SCORE;           end
      def text_scale_floor;    TEXT_SCALE_FLOOR;    end
      def mmr_lambda;          MMR_LAMBDA;          end
      def max_same_type;       MAX_SAME_TYPE;       end
      def max_posts;           MAX_POSTS;           end
      def generic_tags;        GENERIC_TAGS;        end
    end

    # Links to other pages in a page's source: [text](/path) or href="/path".
    LINK_RE = %r{\]\((/[^)\s]*)|href="(/[^"]*)"}.freeze

    # "/foo#bar", "/foo?x=1" and "/foo/" all mean the page /foo.
    def self.page_url(href)
      url = href.to_s.strip.sub(/[?#].*/, "")
      url.length > 1 ? url.chomp("/") : url
    end

    def self.links_in(text)
      text.to_s.scan(LINK_RE).map { |markdown, html| page_url(markdown || html) }.uniq
    end

    class Generator < Jekyll::Generator
      safe true
      priority :low # after BreadcrumbPageGenerator has added its pages

      def generate(site)
        @settings = Settings.new # scoring constants; link counts are per page
        @rules    = PageRules.new(site.config["nav"], site.layouts)
        warnings  = Set.new
        if site.config.key?("related_pages")
          warnings << "_config.yml: related_pages has moved to front matter `defaults:`; ignored"
        end

        docs           = (site.pages + site.posts.docs).select { |doc| @rules.content_page?(doc) }
        @docs_by_url   = docs.to_h { |doc| [doc.url, doc] }
        @page_settings = docs.to_h { |doc| [doc.url, Settings.for_page(doc, site) { |message| warnings << message }] }
        warnings.each { |message| Jekyll.logger.warn("RelatedPages:", message) }
        @editor_picks  = editor_picks_by_url(docs)
        @candidates    = docs.select { |doc| @rules.suggestable?(doc) }
        rail_docs      = docs.select { |doc| @rules.shows_rail?(doc) && @page_settings[doc.url].enabled }

        build_indexes(indexed_docs(rail_docs))

        rail_docs.each do |doc|
          links = related_docs(doc).map { |related| link_data(related) }
          doc.data["related_links"] = links if !links.empty? && links.size >= @page_settings[doc.url].min_links
        end
      end

      private

      # Only pages that are scored or need a list of their own are indexed
      def indexed_docs(rail_docs)
        picked = @editor_picks.values.flatten.filter_map { |url| @docs_by_url[url] }
        (rail_docs + @candidates + picked).uniq
      end

      def build_indexes(docs)
        text_index = TextIndex.new(docs)
        @scorer    = Scorer.new(text_index: text_index, link_graph: LinkGraph.new(docs),
                                tag_index: TagIndex.new(docs, @settings.generic_tags),
                                settings: @settings, editor_picks: @editor_picks)
        @selector  = MmrSelector.new(text_index: text_index, rules: @rules, settings: @settings)
      end

      def related_docs(doc)
        picked = editor_picks(doc)
        picked + automatic_picks(doc, picked)
      end

      # Pages listed under `related:` in the page's own front matter.
      def editor_picks(doc)
        @editor_picks.fetch(doc.url, []).filter_map { |url| @docs_by_url[url] }.first(@page_settings[doc.url].max_links)
      end

      def automatic_picks(doc, picked)
        slots = @page_settings[doc.url].max_links - picked.size
        return [] if slots <= 0

        candidates = @candidates.reject { |c| c.url == doc.url || picked.include?(c) }
        scored     = @scorer.score_candidates(doc, candidates)
        relevant   = @scorer.above_threshold(scored)
        chosen     = @selector.select(relevant, already_picked: picked, limit: slots)

        log_scores(doc, scored, chosen)
        chosen
      end

      # url => [urls the editor listed], with unknown and self links dropped.
      def editor_picks_by_url(docs)
        urls = docs.map(&:url).to_set
        docs.to_h do |doc|
          listed = Array(doc.data["related"]).map { |url| RelatedPages.page_url(url) }.uniq
          listed.each do |url|
            Jekyll.logger.warn("RelatedPages:", "#{doc.relative_path}: related page #{url} not found") unless urls.include?(url)
          end
          max_links = @page_settings[doc.url].max_links
          if listed.size > max_links
            Jekyll.logger.warn("RelatedPages:", "#{doc.relative_path}: only the first #{max_links} related pages are shown")
          end
          [doc.url, listed.select { |url| urls.include?(url) && url != doc.url }]
        end
      end

      def link_data(doc)
        { "url" => doc.url, "title" => doc.data["title"].to_s,
          "label" => @rules.label_for(doc), "code" => @rules.code_for(doc) }
      end

      def log_scores(doc, scored, chosen)
        return unless Jekyll.logger.level == :debug

        relevance = scored.to_h { |c| [c.doc.url, c.relevance] }
        picks     = chosen.map { |c| format("%s (%.2f)", c.url, relevance[c.url]) }
        Jekyll.logger.debug("RelatedPages:", "#{doc.url} -> #{picks.join(', ')}")
        scored.sort_by { |c| -c.relevance }.first(10).each do |c|
          signals = c.signals.map { |name, value| format("%s=%.2f", name, value) }.join(" ")
          Jekyll.logger.debug("", format("  %.3f %-55s %s", c.relevance, c.doc.url, signals))
        end
      end
    end
  end
end

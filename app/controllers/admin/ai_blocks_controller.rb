class Admin::AiBlocksController < Admin::BaseController
  def index
    scope = AiBlock.includes(:user).recent_first
    scope = scope.where("cardinality(flags) > 0") if params[:flagged] == "true"

    render inertia: "Admin/AiBlocks", props: {
      page_title: "AI Time Review",
      flagged_only: params[:flagged] == "true",
      checks: checks,
      blocks: scope.limit(200).map do |b|
        {
          id: b.id, user: b.user.display_name, project: b.project, repo_url: b.repo_url,
          git: b.git&.to_json, at: Time.zone.at(b.next_at).strftime("%b %-d %H:%M"),
          seconds: b.seconds.round, verdict: b.verdict, reason: b.reason, flags: b.flags
        }
      end
    }
  end

  private

  # How often the big model disagreed with a small "engaged" it was asked to check.
  def checks
    audited = AiBlock.where(small_verdict: "engaged").where.not(big_verdict: [ nil, "unrated" ])
    { audited: audited.count, disagreed: audited.where.not(big_verdict: "engaged").count }
  end
end

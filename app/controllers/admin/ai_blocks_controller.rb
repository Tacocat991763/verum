class Admin::AiBlocksController < Admin::BaseController
  def index
    scope = AiBlock.includes(:user).recent_first
    scope = scope.where("cardinality(flags) > 0") if params[:flagged] == "true"

    render inertia: "Admin/AiBlocks", props: {
      page_title: "AI Time Review",
      flagged_only: params[:flagged] == "true",
      blocks: scope.limit(200).map do |b|
        {
          id: b.id, user: b.user.display_name, project: b.project, repo_url: b.repo_url,
          git: b.git&.to_json, at: Time.zone.at(b.next_at).strftime("%b %-d %H:%M"),
          seconds: b.seconds.round, verdict: b.verdict, reason: b.reason, flags: b.flags
        }
      end
    }
  end
end

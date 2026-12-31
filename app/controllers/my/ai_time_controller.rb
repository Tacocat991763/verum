class My::AiTimeController < InertiaController
  layout "inertia"

  before_action :authenticate_user!

  def show
    render inertia: "AiTime/Show", props: {
      page_title: "AI time",
      periods: periods,
      blocks: current_user.ai_blocks.recent_first.limit(50).map { |b| block_props(b) }
    }
  end

  private

  def periods
    today = Time.current.beginning_of_day
    { "Today" => today, "Last 7 days" => today - 6.days, "Last 30 days" => today - 29.days }.map do |label, from|
      { label: label, **AiTimeSummary.new(current_user, from: from).call }
    end
  end

  def block_props(block)
    {
      id: block.id, project: block.project, seconds: block.seconds.round,
      at: Time.zone.at(block.next_at).strftime("%b %-d %H:%M"),
      verdict: block.verdict, reason: block.reason, flags: block.flags
    }
  end
end

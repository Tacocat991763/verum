# AI time from blocks beside hand-written time from editor heartbeats.
# A moment covered by both counts once in the total.
class AiTimeSummary
  NOT_HAND_WRITTEN = [ "ai coding", "browsing" ].freeze

  def initialize(user, from:, to: Time.current)
    @user = user
    @from = from.to_f
    @to = to.to_f
  end

  def call
    ai = @user.ai_blocks.where(next_at: @from..@to).flat_map(&:spans)
    hand = @user.heartbeats
      .where(time: @from..@to)
      .where("category IS NULL OR category NOT IN (?)", NOT_HAND_WRITTEN)
      .to_span
      .map { |s| [ s[:start_time], s[:end_time] ] }

    { ai_seconds: union(ai), hand_seconds: union(hand), total_seconds: union(ai + hand) }
  end

  private

  # A plain loop: Array#sum can run its block twice for one item, which broke the
  # running "counted up to here" mark and dropped a span from every total.
  def union(spans)
    total = 0.0
    covered_to = -Float::INFINITY
    spans.sort.each do |start, finish|
      total += [ finish - [ start, covered_to ].max, 0 ].max
      covered_to = [ covered_to, finish ].max
    end
    total.round
  end
end

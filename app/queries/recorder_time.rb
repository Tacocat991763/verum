# What the recorder adds to a user's editor time: AI blocks and hands-on spans,
# less whatever editor heartbeats already cover. Adding it to a heartbeat total
# gives human and AI time together, with no moment counted twice in a project.
class RecorderTime
  # range is a range of epoch seconds, or nil for all time.
  def initialize(user, range: nil, without: [])
    @user = user
    @range = range
    @without = without
  end

  def self.range_for(interval, from, to)
    interval = interval.to_s.to_sym
    if interval == :custom
      (from.present? ? Time.zone.parse(from).beginning_of_day.to_f : 0)..(to.present? ? Time.zone.parse(to).end_of_day.to_f : 1e11)
    elsif Heartbeat::RANGES.key?(interval)
      range = Heartbeat::RANGES.fetch(interval).fetch(:calculate).call
      range.begin.to_f..range.end.to_f
    end
  end

  def self.union(spans)
    total = 0.0
    covered_to = -Float::INFINITY
    spans.sort.each do |start, finish|
      total += [ finish - [ start, covered_to ].max, 0 ].max
      covered_to = [ covered_to, finish ].max
    end
    total
  end

  # { project => seconds the recorder adds }
  def by_project(only: nil)
    grouped = spans
    grouped = grouped.slice(*only) if only
    grouped.to_h { |project, own| [ project, added(own, @user.heartbeats.where(project: project)).round ] }
      .select { |_, seconds| seconds.positive? }
  end

  # For a total over several projects, where work done at once counts once.
  def total(only: nil)
    grouped = spans
    grouped = grouped.slice(*only) if only
    scope = @user.heartbeats
    scope = scope.where(project: only) if only
    scope = scope.where.not(project: @without).or(scope.where(project: nil)) if @without.any?
    added(grouped.values.flatten(1), scope).round
  end

  # Splits totals that already include recorder time: { project => AI seconds }.
  # AI is the editor's "ai coding" time plus the AI blocks, once where they
  # overlap. Whatever is left of a total is human time.
  def ai_by_project(totals)
    scope = @user.heartbeats
    scope = scope.where(time: @range) if @range
    editor = scope.project_time_breakdown(totals.keys)
    blocks = block_spans

    totals.to_h do |project, total|
      extra = added(blocks.fetch(project, []), @user.heartbeats.where(project: project, category: "ai coding"))
      [ project, [ (editor.dig(project, :ai).to_f + extra).round, total ].min ]
    end
  end

  private

  def block_spans
    @block_spans ||= begin
      blocks = @user.ai_blocks.where.not(project: @without).where("seconds > 0")
      blocks = blocks.where(next_at: @range) if @range
      blocks.select(:id, :project, :next_at, :seconds, :attended)
        .flat_map { |block| block.spans.map { |span| [ block.project, span ] } }
        .group_by(&:first).transform_values { |list| list.map(&:last) }
    end
  end

  def spans
    @spans ||= begin
      hands = RecorderSpan.where(user_id: @user.id).where.not(project: @without)
      hands = hands.where(ended_at: @range) if @range
      rows = hands.pluck(:project, :started_at, :ended_at).map { |project, start, finish| [ project, [ start, finish ] ] }
      rows.group_by(&:first).transform_values { |list| list.map(&:last) }
        .merge(block_spans) { |_, own, blocks| blocks + own }
    end
  end

  def added(own, heartbeats)
    return 0 if own.empty?

    margin = Heartbeat.heartbeat_timeout_duration.to_i
    window = (own.map(&:first).min - margin)..(own.map(&:last).max + margin)
    editor = heartbeats.where(time: window).to_span.map { |s| [ s[:start_time], s[:end_time] ] }
    self.class.union(own + editor) - self.class.union(editor)
  end
end

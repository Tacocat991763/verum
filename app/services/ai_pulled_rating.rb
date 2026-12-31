# The same two-model rating as AiTwoModelRating, for a machine that fetches the
# work: one request is handed out at a time and the answer is sent back later.
class AiPulledRating
  # What to ask a model next about this block, or nil when nothing is needed.
  def self.next_request(block)
    return unless block.verdict == "waiting" && block.pending_text.present?

    block.touch # to the back of the queue, so one that keeps failing cannot hold up the rest

    tier = tier_for(block)
    model = tier == "small" ? AiRating.small_model : AiRating.big_model
    request = AiRating.chat_request(metrics: block.attributes, text: JSON.parse(block.pending_text), model: model[:model])
    return { block_id: block.id, tier:, request: } if request

    block.settle!(*AiRating::TOO_LONG)
    nil
  end

  # Takes a model's answer. One for a block that has moved on is ignored.
  def self.answer(block, tier:, body:)
    block.with_lock do
      next unless block.verdict == "waiting" && tier == tier_for(block)

      verdict, reason = AiRating.parse(body)
      if tier == "big"
        block.settle!(verdict, reason, big_verdict: verdict)
      elsif verdict == "engaged" && !AiTwoModelRating.audited?(block)
        block.settle!(verdict, reason, small_verdict: verdict)
      else
        block.update!(small_verdict: verdict) # the big model decides
      end
    end
  end

  def self.tier_for(block) = AiRating.small_model && block.small_verdict.blank? ? "small" : "big"
  private_class_method :tier_for
end

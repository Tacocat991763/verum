# Rates one waiting block. If the model is out of reach the block is left as it
# is, and AiRatingSweepJob queues it again.
class AiRatingJob < ApplicationJob
  queue_as :literally_whenever

  include GoodJob::ActiveJobExtensions::Concurrency

  good_job_control_concurrency_with(total_limit: 1, key: -> { "ai_rating_job_#{arguments.first}" })

  def perform(block_id)
    return unless AiRating.push? # otherwise a rating machine fetches the work

    block = AiBlock.waiting.find_by(id: block_id)
    return if block&.pending_text.blank?

    # The model is called outside the lock, so no transaction waits on it.
    result = AiTwoModelRating.call(block)
    block.with_lock do
      next unless block.verdict == "waiting"

      block.settle!(result.delete(:verdict), result.delete(:reason), **result)
    end
  rescue AiRating::Unavailable => e
    Rails.logger.warn("AI rating of block #{block_id} put off: #{e.message}")
  end
end

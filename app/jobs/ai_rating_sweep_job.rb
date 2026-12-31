# Deletes text that has waited too long, then queues what is still waiting.
class AiRatingSweepJob < ApplicationJob
  queue_as :latency_5m

  def perform
    AiBlock.waiting.where(created_at: ..AiBlock::KEEP_TEXT_FOR.ago).find_each do |block|
      block.with_lock do
        block.settle!("unrated", "No rating in time.") if block.verdict == "waiting"
      end
    end

    AiBlock.waiting.in_batches do |batch|
      batch.ids.each { |id| AiRatingJob.perform_later(id) }
    end
  end
end

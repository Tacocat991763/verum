require "test_helper"

class AiTimeSummaryTest < ActiveSupport::TestCase
  test "counts every block, and overlapping moments once" do
    user = create(:user)
    start = 1.hour.ago.to_f
    add_block(user, "a", ends: start + 100, seconds: 100)
    add_block(user, "b", ends: start + 150, seconds: 100) # overlaps the first by 50
    add_block(user, "c", ends: start + 500, seconds: 30)

    summary = AiTimeSummary.new(user, from: 2.hours.ago).call

    assert_equal 180, summary[:ai_seconds]
    assert_equal 180, summary[:total_seconds]
  end

  private

  def add_block(user, uid, ends:, seconds:)
    user.ai_blocks.create!(
      uid: uid, project: "game", replied_at: ends - seconds, next_at: ends, reply_words: 10,
      next_words: 2, measured: true, tool_s: seconds, typing_s: 0, scrolled: false,
      text_hash: "x", seconds: seconds, verdict: "engaged", reason: "", flags: []
    )
  end
end

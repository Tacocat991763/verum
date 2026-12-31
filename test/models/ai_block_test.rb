require "test_helper"

class AiBlockTest < ActiveSupport::TestCase
  # The same values are in client/test_client.py, so both languages stay in step.
  test "hashes match the recorder" do
    text = { "history" => [ [ "a", "b" ] ], "prompt" => "why", "reply" => "gravity é", "next_prompt" => "okay" }
    metrics = {
      "id" => "c", "project" => "game", "replied_at" => 1000.0, "next_at" => 1900.5,
      "reply_words" => 600, "next_words" => 1, "measured" => true, "tool_s" => 360.0,
      "typing_s" => 0.0, "scrolled" => false, "text_hash" => AiBlock.text_digest(text)
    }

    assert_equal "07bc3d6e3a2aef5bb1fe0d9da5c1dcdec8ef116143b2e61a2f79775795df27ea", AiBlock.text_digest(text)
    assert_equal "0cbbe8ecd280f319a153b7aef5580a7ea72fe8d539f5ca189c86c247046c8abe", AiBlock.fingerprint(metrics)
  end

  test "reading counts while attended, capped by reply length" do
    metrics = { "measured" => true, "replied_at" => 0.0, "next_at" => 900.0, "tool_s" => 800.0,
                "typing_s" => 0.0, "scrolled" => true, "reply_words" => 200 }

    assert_equal 120, AiBlock.count(metrics, "engaged").first
    assert_equal 120, AiBlock.count(metrics.merge("scrolled" => false), "engaged").first
    assert_equal 0, AiBlock.count(metrics.merge("tool_s" => 0.0), "engaged").first
    assert_equal 0, AiBlock.count(metrics, "not_engaged").first
    assert_equal 0, AiBlock.count(metrics.merge("measured" => false), "engaged").first
  end
end

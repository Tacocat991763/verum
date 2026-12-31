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

    assert_equal "53d589457972b251bf771a117260af55c07fa11df578e9e6a528d71b000ba974", AiBlock.text_digest(text)
    assert_equal "faab7e78ae199235c783ec735a55a9d2a8d43d84d5b0efb62226ef2b8aec375c", AiBlock.fingerprint(metrics)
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

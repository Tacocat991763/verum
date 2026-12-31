require "test_helper"
require "webmock/minitest"

class Api::V1::Ai::BlocksControllerTest < ActionDispatch::IntegrationTest
  setup do
    @user = create(:user)
    @headers = { "Authorization" => "Bearer #{@user.api_keys.create!(name: "recorder").token}" }
    @ai_env = ENV.to_h.slice("VERUM_AI_URL", "VERUM_AI_MODEL")
    ENV["VERUM_AI_URL"] = "http://model.test"
    ENV["VERUM_AI_MODEL"] = "open-model"
  end

  teardown do
    %w[VERUM_AI_URL VERUM_AI_MODEL].each { |k| ENV[k] = @ai_env[k] }
  end

  test "counts a fingerprinted block once and stores no text" do
    model_says "engaged"
    fingerprint block

    2.times { submit block }

    assert_response :success
    assert_equal 120, response.parsed_body["seconds"]
    assert_equal 1, @user.ai_blocks.count
    assert_not_includes @user.ai_blocks.sole.attributes.to_json, "floaty"
  end

  test "edited numbers count nothing" do
    model_says "engaged"
    fingerprint block

    submit block.merge("tool_s" => 899.0)

    assert_equal 0, response.parsed_body["seconds"]
    assert_includes response.parsed_body["flags"], "no matching fingerprint"
  end

  test "saves nothing when the model is down, so it can be sent again" do
    stub_request(:post, "http://model.test/v1/chat/completions").to_return(status: 500)
    fingerprint block

    submit block

    assert_response :service_unavailable
    assert_equal 0, @user.ai_blocks.count
  end

  test "rejects malformed blocks and missing keys" do
    submit block.merge("seconds" => 9999)
    assert_response :unprocessable_entity

    post api_v1_ai_blocks_path, params: {}, as: :json
    assert_response :unauthorized
  end

  private

  def block
    @block ||= begin
      text = { "history" => [], "prompt" => "why is my jump floaty", "reply" => "gravity", "next_prompt" => "okay" }
      finish = Time.current.to_f.round(1) - 60
      { "id" => "abc", "project" => "game", "replied_at" => finish - 900, "next_at" => finish,
        "reply_words" => 200, "next_words" => 1, "measured" => true, "tool_s" => 800.0,
        "typing_s" => 0.0, "scrolled" => true, "text_hash" => AiBlock.text_digest(text), "text" => text }
    end
  end

  def model_says(verdict)
    content = { verdict: verdict, reason: "test" }.to_json
    stub_request(:post, "http://model.test/v1/chat/completions")
      .to_return(status: 200, body: { choices: [ { message: { content: content } } ] }.to_json)
  end

  def fingerprint(value)
    post api_v1_ai_fingerprints_path, params: { fingerprints: [ AiBlock.fingerprint(value) ] }, headers: @headers, as: :json
    assert_response :no_content
  end

  def submit(value)
    post api_v1_ai_blocks_path, params: { project: "game", repo: "", git: nil, block: value }, headers: @headers, as: :json
  end
end

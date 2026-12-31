require "test_helper"

class PulledRatingTest < ActionDispatch::IntegrationTest
  SETTINGS = %w[VERUM_AI_URL VERUM_AI_MODEL VERUM_AI_SMALL_MODEL VERUM_AI_AUDIT_PERCENT VERUM_AI_WORKER_TOKEN].freeze

  setup do
    @previous = ENV.to_h.slice(*SETTINGS)
    ENV.update("VERUM_AI_URL" => nil, "VERUM_AI_MODEL" => "big", "VERUM_AI_SMALL_MODEL" => nil,
               "VERUM_AI_AUDIT_PERCENT" => "0", "VERUM_AI_WORKER_TOKEN" => "worker-secret")
    text = { "history" => [], "prompt" => "why", "reply" => "gravity", "next_prompt" => "make it jump" }
    @block = create(:user).ai_blocks.create!(
      uid: "a", project: "game", replied_at: 1000, next_at: 1200, reply_words: 200, next_words: 3,
      measured: true, tool_s: 150, typing_s: 30, scrolled: false, text_hash: "x",
      verdict: "waiting", seconds: 150, reason: "waiting", flags: [], pending_text: text.to_json
    )
  end

  teardown { SETTINGS.each { |key| ENV[key] = @previous[key] } }

  test "the work is only handed to the right token" do
    get "/api/internal/ratings"
    assert_response :unauthorized
    get "/api/internal/ratings", headers: token("wrong")
    assert_response :unauthorized

    ENV["VERUM_AI_WORKER_TOKEN"] = nil
    get "/api/internal/ratings", headers: token("")
    assert_response :unauthorized
  end

  test "a block that keeps failing goes to the back of the queue" do
    second = @block.user.ai_blocks.create!(@block.attributes.except("id", "uid", "pending_text", "created_at", "updated_at")
      .merge(uid: "b", pending_text: @block.pending_text))

    order = 2.times.map do
      travel 1.minute
      fetch.map { |item| item["block_id"] }
    end

    assert_equal [ [ @block.id, second.id ], [ @block.id, second.id ] ], order
    travel 1.minute
    second.update_column(:updated_at, 1.hour.ago)
    assert_equal second.id, fetch.first["block_id"]
  end

  test "the big model alone decides when there is no small one" do
    item = fetch.sole
    assert_equal [ "big", "big" ], [ item["tier"], item.dig("request", "model") ]
    assert_includes item.dig("request", "messages", 1, "content"), "make it jump"

    reply(item, "not_engaged")

    assert_equal [ "not_engaged", "not_engaged", nil, 30.0 ],
                 @block.reload.values_at(:verdict, :big_verdict, :pending_text, :seconds)
    assert_empty fetch
  end

  test "a small model's doubt goes on to the big one" do
    ENV["VERUM_AI_SMALL_MODEL"] = "small"
    first = fetch.sole
    assert_equal "small", first["tier"]
    reply(first, "unsure")
    second = fetch.sole
    assert_equal "big", second["tier"]

    reply(first, "engaged") # late, for a step already taken
    assert_equal "waiting", @block.reload.verdict
    reply(second, "engaged")

    assert_equal [ "engaged", "unsure", "engaged" ], @block.reload.values_at(:verdict, :small_verdict, :big_verdict)
  end

  private

  def token(value) = { "Authorization" => "Bearer #{value}" }

  def fetch
    get "/api/internal/ratings", headers: token("worker-secret")
    assert_response :success
    response.parsed_body["work"]
  end

  def reply(item, verdict)
    body = { choices: [ { message: { content: { verdict:, reason: "Because." }.to_json } } ] }.to_json
    post "/api/internal/ratings", params: { block_id: item["block_id"], tier: item["tier"], answer: body },
                                  headers: token("worker-secret"), as: :json
    assert_response :no_content
  end
end

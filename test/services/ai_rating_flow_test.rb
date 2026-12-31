require "test_helper"
require "webmock/minitest"

class AiRatingFlowTest < ActiveSupport::TestCase
  include ActiveJob::TestHelper

  URL = "http://model.test"
  SETTINGS = %w[VERUM_AI_URL VERUM_AI_MODEL VERUM_AI_SMALL_MODEL VERUM_AI_AUDIT_PERCENT].freeze

  setup do
    @adapter = ActiveJob::Base.queue_adapter
    ActiveJob::Base.queue_adapter = :test
    @previous = ENV.to_h.slice(*SETTINGS)
    ENV.update("VERUM_AI_URL" => URL, "VERUM_AI_MODEL" => "big",
               "VERUM_AI_SMALL_MODEL" => "small", "VERUM_AI_AUDIT_PERCENT" => "0")
    @user = create(:user)
  end

  teardown do
    ActiveJob::Base.queue_adapter = @adapter
    SETTINGS.each { |key| ENV[key] = @previous[key] }
  end

  test "an upload waits, with its text encrypted and reading time counted" do
    block = submit

    assert_equal "waiting", block.verdict
    assert_equal 120, block.seconds
    assert_includes block.pending_text, "make it jump"
    assert_not_includes block.ciphertext_for(:pending_text), "make it jump"
    assert_enqueued_with(job: AiRatingJob, args: [ block.id ])
  end

  test "a small model's engaged stands, and the text is deleted" do
    small = stub_model("small", "engaged")
    block = rate(submit)

    assert_equal [ "engaged", "engaged", nil, nil ], block.values_at(:verdict, :small_verdict, :big_verdict, :pending_text)
    assert_requested small
    assert_not_requested :post, "#{URL}/v1/chat/completions", body: /"model":"big"/
  end

  test "anything else goes to the big model, which decides" do
    stub_model("small", "unsure")
    stub_model("big", "not_engaged")
    block = rate(submit)

    assert_equal [ "not_engaged", "unsure", "not_engaged" ], block.values_at(:verdict, :small_verdict, :big_verdict)
    assert_equal 0, block.seconds
  end

  test "a sampled engaged is checked by the big model" do
    ENV["VERUM_AI_AUDIT_PERCENT"] = "100"
    stub_model("small", "engaged")
    stub_model("big", "not_engaged")

    assert_equal "not_engaged", rate(submit).verdict
  end

  test "stays waiting while a needed model is out of reach" do
    stub_model("small", "not_engaged")
    stub_request(:post, "#{URL}/v1/chat/completions").with(body: /"model":"big"/).to_timeout
    block = rate(submit)

    assert_equal "waiting", block.verdict
    assert_equal 120, block.seconds
    assert block.pending_text.present?
  end

  test "text is deleted after seven days without a rating" do
    block = submit
    block.update!(created_at: 8.days.ago)

    AiRatingSweepJob.perform_now

    assert_equal [ "unrated", nil ], block.reload.values_at(:verdict, :pending_text)
    assert_equal 120, block.seconds
  end

  test "keeps no text when no model is set up" do
    ENV["VERUM_AI_URL"] = nil

    assert_equal [ "unrated", nil ], submit.values_at(:verdict, :pending_text)
  end

  test "upload text is kept out of request logs" do
    filtered = ActiveSupport::ParameterFilter.new(Rails.application.config.filter_parameters)
      .filter("block" => { "text" => { "prompt" => "private words" } })

    assert_not_includes filtered.to_s, "private words"
  end

  private

  def submit
    text = { "history" => [], "prompt" => "make it jump", "reply" => "done", "next_prompt" => "higher" }
    ends = 1.minute.ago.to_f
    block = {
      "id" => "one", "project" => "game", "replied_at" => ends - 300, "next_at" => ends,
      "reply_words" => 200, "next_words" => 1, "measured" => true, "tool_s" => 200.0,
      "typing_s" => 0.0, "scrolled" => true, "text_hash" => AiBlock.text_digest(text), "text" => text
    }
    @user.ai_fingerprints.create!(digest: AiBlock.fingerprint(block), created_at: Time.zone.at(ends))

    AiBlockSubmission.call(user: @user, project: "game", repo: nil, git: nil, block: block)
  end

  def rate(block)
    AiRatingJob.perform_now(block.id)
    block.reload
  end

  def stub_model(name, verdict)
    content = { verdict: verdict, reason: "Because." }.to_json
    stub_request(:post, "#{URL}/v1/chat/completions").with(body: /"model":"#{name}"/)
      .to_return(body: { choices: [ { message: { content: content } } ] }.to_json)
  end
end

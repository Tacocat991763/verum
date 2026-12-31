# Rates one waiting block. The small model's "engaged" stands. Anything else goes
# to the big model, as does a random sample of "engaged" to check the small one.
class AiTwoModelRating < ApplicationService
  def self.call(...) = new(...).call

  AUDIT_PERCENT = 5

  # Keyed to the server's secret, so a builder cannot tell which blocks are
  # checked, and the same block gets the same answer when asked again.
  def self.audited?(block)
    percent = Integer(ENV.fetch("VERUM_AI_AUDIT_PERCENT", AUDIT_PERCENT))
    mac = OpenSSL::HMAC.hexdigest("SHA256", Rails.application.secret_key_base, "audit:#{block.id}")
    mac.first(8).to_i(16) % 100 < percent
  end

  def initialize(block)
    @block = block
    @text = JSON.parse(block.pending_text)
  end

  # Returns what AiBlock#settle! takes. Raises AiRating::Unavailable when a
  # model that is needed cannot be reached, so the block stays waiting.
  def call
    small = AiRating.small_model
    return big_only unless small

    verdict, reason = ask(small)
    return { verdict:, reason:, small_verdict: verdict } if verdict == "engaged" && !self.class.audited?(block)

    begin
      big_only.merge(small_verdict: verdict)
    rescue AiRating::Unavailable
      raise unless verdict == "engaged" # only an audit, so the answer we have stands

      { verdict:, reason:, small_verdict: verdict }
    end
  end

  private

  attr_reader :block, :text

  def big_only
    verdict, reason = ask(AiRating.big_model)
    { verdict:, reason:, big_verdict: verdict }
  end

  def ask(model) = AiRating.call(metrics: block.attributes, text:, **model)
end

# One reply from an AI and the person's next prompt, with what their recorder saw
# in between. The server works out the time; the client's idea of it is ignored.
class AiBlock < ApplicationRecord
  READ_WPM = 100 # deliberately slow, so careful readers are not punished
  TYPE_WPM = 20
  SHORT_REPLY_WORDS = 150 # fits on screen, so no scrolling is expected
  MAX_RESPOND_SECONDS = 600

  FLOATS = %w[replied_at next_at tool_s typing_s].freeze
  INTEGERS = %w[reply_words next_words].freeze
  BOOLEANS = %w[measured scrolled].freeze
  # The order matters: client/core.py hashes the same values in the same order.
  METRICS = %w[id project replied_at next_at reply_words next_words
               measured tool_s typing_s scrolled text_hash].freeze

  # A waiting block's text is deleted after this long, rated or not.
  KEEP_TEXT_FOR = 7.days

  belongs_to :user

  encrypts :pending_text

  validates :uid, presence: true, uniqueness: { scope: :user_id }
  validates :project, presence: true, length: { maximum: 100 }

  scope :recent_first, -> { order(next_at: :desc) }
  scope :waiting, -> { where(verdict: "waiting") }

  def self.digest(parts) = Digest::SHA256.hexdigest(parts.join("\0"))

  def self.text_digest(text)
    digest(text["history"].flatten + text.values_at("prompt", "reply", "next_prompt"))
  end

  def self.fingerprint(metrics)
    digest(METRICS.map do |key|
      FLOATS.include?(key) ? format("%.1f", metrics[key]) : metrics[key].to_s
    end)
  end

  # Returns [seconds, explanation]. The AI supplies only the verdict, never the time.
  def self.count(metrics, verdict)
    return [ 0.0, "Not recorded." ] unless metrics["measured"]

    gap = [ metrics["next_at"] - metrics["replied_at"], 0 ].max
    tool = metrics["tool_s"].clamp(0, gap)
    typing = metrics["typing_s"].clamp(0, tool)
    respond = [ typing, MAX_RESPOND_SECONDS ].min
    evidence = metrics["scrolled"] || metrics["reply_words"] <= SHORT_REPLY_WORDS
    read = evidence ? [ tool - typing, metrics["reply_words"] * 60.0 / READ_WPM ].min : 0

    return [ respond.to_f, "AI: reply does not show engagement, so only replying counts." ] if verdict == "not_engaged"

    why = evidence ? "Reading and replying." : "Long reply, no scrolling, so only replying counts."
    why += " Provisional." if verdict == "unrated"
    why += " Waiting for rating." if verdict == "waiting"
    why += " AI was unsure." if verdict == "unsure"
    [ (read + respond).to_f, why ]
  end

  # Records the outcome and drops the text. The time is worked out again from
  # what the recorder saw, so the verdict is the only thing a model decides.
  def settle!(verdict, reason, **models)
    seconds, explanation = self.class.count(attributes, verdict)
    seconds = 0.0 if flags.include?("no matching fingerprint")

    update!(
      verdict: verdict, seconds: seconds, pending_text: nil,
      reason: [ explanation, reason ].compact_blank.join(" ").first(500), **models
    )
  end

  # When the counted time happened, ending at the next prompt.
  def span = [ next_at - seconds, next_at ]
end

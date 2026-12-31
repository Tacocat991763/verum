# A stretch of hands-on work in a coding tool, seen by the recorder between the
# AI exchanges it also reports. No AI judges these, so they count toward project
# totals but not leaderboards.
class RecorderSpan < ApplicationRecord
  MAX_LENGTH = 12.hours.to_i

  belongs_to :user

  validates :project, presence: true, length: { maximum: 100 }
  validates :started_at, numericality: { greater_than: 0 }
  validate :sensible_times

  private

  def sensible_times
    return if started_at.nil? || ended_at.nil?

    unless ended_at > started_at && ended_at - started_at <= MAX_LENGTH && ended_at <= Time.current.to_f + 60
      errors.add(:ended_at, "is not a possible time")
    end
  end
end

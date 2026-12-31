# A hash of a block, sent while it was being recorded, before anyone could tidy it up.
class AiFingerprint < ApplicationRecord
  belongs_to :user

  validates :digest, format: { with: /\A[0-9a-f]{64}\z/ }
end

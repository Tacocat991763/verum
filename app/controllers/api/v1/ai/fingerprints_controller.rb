class Api::V1::Ai::FingerprintsController < Api::V1::Ai::BaseController
  MAX = 500

  def create
    digests = params[:fingerprints]
    valid = digests.is_a?(Array) && digests.size.between?(1, MAX) &&
      digests.all? { |d| d.is_a?(String) && d.match?(/\A[0-9a-f]{64}\z/) }
    return render json: { error: "Send 1 to #{MAX} fingerprints." }, status: :unprocessable_entity unless valid

    # The first arrival keeps its time, so sending again cannot move it.
    now = Time.current
    AiFingerprint.insert_all(
      digests.uniq.map { |d| { user_id: current_user.id, digest: d, created_at: now } },
      unique_by: [ :user_id, :digest ], record_timestamps: false
    )
    head :no_content
  end
end

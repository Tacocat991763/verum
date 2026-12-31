class AddRecorderOauthApplication < ActiveRecord::Migration[8.1]
  def up = OauthApplication.ensure_recorder!

  def down = OauthApplication.where(uid: OauthApplication::RECORDER_UID).destroy_all
end

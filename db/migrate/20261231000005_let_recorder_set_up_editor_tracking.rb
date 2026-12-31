class LetRecorderSetUpEditorTracking < ActiveRecord::Migration[8.1]
  def up = OauthApplication.ensure_recorder!.admin_update!(scopes: OauthApplication::RECORDER_SCOPES)

  def down = OauthApplication.ensure_recorder!.admin_update!(scopes: "recorder")
end

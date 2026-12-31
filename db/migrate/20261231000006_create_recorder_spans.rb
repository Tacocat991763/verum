class CreateRecorderSpans < ActiveRecord::Migration[8.1]
  def change
    create_table :recorder_spans do |t|
      t.belongs_to :user, null: false, index: false
      t.string :project, null: false
      t.float :started_at, null: false
      t.float :ended_at, null: false
      t.timestamps
    end
    add_index :recorder_spans, [ :user_id, :started_at ], unique: true
  end
end

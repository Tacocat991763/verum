class CreateAiBlocks < ActiveRecord::Migration[8.1]
  def change
    create_table :ai_fingerprints do |t|
      t.references :user, null: false, foreign_key: true, index: false
      t.string :digest, null: false
      t.datetime :created_at, null: false
      t.index [ :user_id, :digest ], unique: true
    end

    # One reply from an AI and the next prompt. The text of both is never stored.
    create_table :ai_blocks do |t|
      t.references :user, null: false, foreign_key: true, index: false
      t.string :uid, null: false
      t.string :project, null: false
      t.string :repo_url
      t.jsonb :git
      t.float :replied_at, null: false
      t.float :next_at, null: false
      t.integer :reply_words, null: false
      t.integer :next_words, null: false
      t.float :tool_s, null: false
      t.float :typing_s, null: false
      t.boolean :measured, null: false
      t.boolean :scrolled, null: false
      t.string :text_hash, null: false
      t.float :seconds, null: false
      t.string :verdict, null: false
      t.string :reason, null: false
      t.string :flags, array: true, default: [], null: false
      t.timestamps
      t.index [ :user_id, :uid ], unique: true
      t.index [ :user_id, :next_at ]
    end
  end
end

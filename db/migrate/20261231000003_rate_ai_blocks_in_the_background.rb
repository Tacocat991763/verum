class RateAiBlocksInTheBackground < ActiveRecord::Migration[8.1]
  def change
    add_column :ai_blocks, :pending_text, :text # encrypted, and only while waiting
    add_column :ai_blocks, :small_verdict, :string
    add_column :ai_blocks, :big_verdict, :string
    add_index :ai_blocks, :created_at, where: "verdict = 'waiting'", name: "index_ai_blocks_waiting"
  end
end

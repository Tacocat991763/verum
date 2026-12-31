class OnboardingMailer < ApplicationMailer
  layout false

  def welcome(user, recipient_email:)
    @user = user
    # mail(
    #   to: recipient_email,
    #   subject: "Welcome to Verum!"
    # )
  end

  def check_in(user, recipient_email:)
    @user = user
    from_email = ENV.fetch("ONBOARDING_CHECK_IN_FROM_EMAIL", "Verum <verum@localhost>")
    reply_to = ENV.fetch("SMTP_FROM_EMAIL", "verum@localhost")

    mail(
      to: recipient_email,
      from: from_email,
      cc: from_email,
      reply_to:,
      subject: "How're you finding Verum?"
    )
  end
end

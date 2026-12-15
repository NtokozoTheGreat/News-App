def can_edit_article(journalist, article):
    """
    Only the journalist who owns an article can edit it
    while it is a draft or has requested changes.
    """

    return (
        article.journalist_id == journalist.id
        and article.status in ["draft", "changes_requested"]
    )


def can_submit_article(journalist, article):
    """
    The article owner can submit a draft or a corrected
    article for editorial review.
    """

    if article.journalist_id != journalist.id:
        return False

    if article.status not in ["draft", "changes_requested"]:
        return False

    # Independent journalist
    if article.publisher_membership is None:
        return True

    # Publisher-affiliated journalist
    membership = article.publisher_membership

    return (
        membership.journalist_id == journalist.id
        and membership.can_submit_articles()
    )


def can_review_article(reviewer, article, reviewer_membership=None):
    """
    Independent journalists can review their own articles.

    Publisher articles can only be reviewed by an active
    editor or publisher admin belonging to that publisher.
    """

    if article.status != "review":
        return False

    # Independent journalist
    if article.publisher_membership is None:
        return (
            article.journalist_id == reviewer.id
            and reviewer_membership is None
        )

    # Publisher article
    if reviewer_membership is None:
        return False

    return (
        reviewer_membership.journalist_id == reviewer.id
        and reviewer_membership.publisher_id
        == article.publisher_membership.publisher_id
        and reviewer_membership.can_review_articles()
    )


def can_publish_article(journalist, article, membership=None):
    """
    Independent journalists can publish their own approved
    articles. Publisher articles require an active publisher admin.
    """

    if article.status != "approved":
        return False

    # Independent journalist
    if article.publisher_membership is None:
        return (
            article.journalist_id == journalist.id
            and membership is None
        )

    # Publisher article
    if membership is None:
        return False

    return (
        membership.journalist_id == journalist.id
        and membership.publisher_id
        == article.publisher_membership.publisher_id
        and membership.can_publish_articles()
    )
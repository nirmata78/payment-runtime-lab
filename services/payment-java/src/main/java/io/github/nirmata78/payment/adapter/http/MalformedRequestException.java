package io.github.nirmata78.payment.adapter.http;

/**
 * The body isn't what the contract describes. The message can be shown to the caller and logged: it never repeats what
 * was sent, which could be a card number (hard rule 14). There is no cause for the same reason, because Jackson's messages
 * quote the body.
 */
public final class MalformedRequestException extends RuntimeException {

    private static final long serialVersionUID = 1;

    MalformedRequestException(String message) {
        super(message);
    }
}

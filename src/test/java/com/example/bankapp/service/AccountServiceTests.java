package com.example.bankapp.service;

import com.example.bankapp.model.Account;
import com.example.bankapp.model.Transaction;
import com.example.bankapp.repository.AccountRepository;
import com.example.bankapp.repository.TransactionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.security.crypto.password.PasswordEncoder;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AccountServiceTests {

    private AccountRepository accountRepository;
    private TransactionRepository transactionRepository;
    private AccountService accountService;

    @BeforeEach
    void setUp() {
        accountRepository = mock(AccountRepository.class);
        transactionRepository = mock(TransactionRepository.class);
        accountService = new AccountService(accountRepository, transactionRepository,
                mock(PasswordEncoder.class));
    }

    @Test
    void depositAddsAmountToBalance() {
        Account account = new Account("alice", "encoded-password");
        account.setBalance(new BigDecimal("100.00"));

        accountService.deposit(account, new BigDecimal("20.00"));

        assertEquals(new BigDecimal("120.00"), account.getBalance());
    }

    @Test
    void withdrawAllowsEntireBalance() {
        Account account = new Account("alice", "encoded-password");
        account.setBalance(new BigDecimal("100.00"));

        boolean withdrawn = accountService.withdraw(account, new BigDecimal("100.00"));

        assertTrue(withdrawn);
        assertEquals(new BigDecimal("0.00"), account.getBalance());
    }

    @Test
    void transferRecordsIncomingTransactionForRecipient() {
        Account sender = new Account("alice", "encoded-password");
        sender.setBalance(new BigDecimal("100.00"));
        Account recipient = new Account("bob", "encoded-password");
        recipient.setBalance(new BigDecimal("10.00"));
        when(accountRepository.findByUsername("bob")).thenReturn(Optional.of(recipient));

        String error = accountService.transferAmount(sender, "bob", new BigDecimal("20.00"));

        assertNull(error);
        assertEquals(new BigDecimal("80.00"), sender.getBalance());
        assertEquals(new BigDecimal("30.00"), recipient.getBalance());
        ArgumentCaptor<Transaction> captor = ArgumentCaptor.forClass(Transaction.class);
        verify(transactionRepository, times(2)).save(captor.capture());
        List<Transaction> transactions = captor.getAllValues();
        Transaction incoming = transactions.get(1);
        assertEquals("Transfer In", incoming.getType());
        assertEquals(new BigDecimal("20.00"), incoming.getAmount());
        assertEquals(recipient, incoming.getAccount());
    }
}

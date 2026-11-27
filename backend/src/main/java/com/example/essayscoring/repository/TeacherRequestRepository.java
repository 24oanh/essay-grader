package com.example.essayscoring.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.example.essayscoring.entity.TeacherRequest;
import com.example.essayscoring.entity.TeacherRequestStatus;
import com.example.essayscoring.entity.User;

public interface TeacherRequestRepository extends JpaRepository<TeacherRequest, Long> {
    List<TeacherRequest> findAllByUserOrderByCreatedAtDesc(User user);
    List<TeacherRequest> findAllByOrderByCreatedAtDesc();
    List<TeacherRequest> findAllByStatusOrderByCreatedAtDesc(TeacherRequestStatus status);
    boolean existsByUserAndStatus(User user, TeacherRequestStatus status);

    void deleteAllByUser(User user);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update TeacherRequest t set t.reviewer = null where t.reviewer = :user")
    void clearReviewer(@Param("user") User user);
}
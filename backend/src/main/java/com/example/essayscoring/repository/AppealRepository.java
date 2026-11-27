package com.example.essayscoring.repository;

import java.util.Collection;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.example.essayscoring.entity.Appeal;
import com.example.essayscoring.entity.AppealStatus;
import com.example.essayscoring.entity.EssayResult;
import com.example.essayscoring.entity.User;

public interface AppealRepository extends JpaRepository<Appeal, Long> {
    List<Appeal> findAllByStudentOrderByCreatedAtDesc(User student);
    List<Appeal> findAllByOrderByCreatedAtDesc();
    List<Appeal> findAllByStatusOrderByCreatedAtDesc(AppealStatus status);
    boolean existsByEssay(EssayResult essay);

    // Dùng khi xóa bài luận (gọi trong @Transactional)
    void deleteAllByEssay(EssayResult essay);
    void deleteAllByEssayIn(Collection<EssayResult> essays);

    // Dùng khi admin xóa tài khoản
    void deleteAllByStudent(User student);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("update Appeal a set a.reviewer = null where a.reviewer = :user")
    void clearReviewer(@Param("user") User user);
}